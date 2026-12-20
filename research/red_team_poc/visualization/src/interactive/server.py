"""Local-only HTTP server for the Stage 2 Red-Team explorer."""

from __future__ import annotations

import argparse
import json
import mimetypes
import threading
import webbrowser
from collections import OrderedDict
from concurrent.futures import Future, ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import parse_qs, unquote, urlparse

from .catalog import APP_ROOT, CombinedTrialCatalog, TrialCatalog
from .replay import reconstruct_model_state, verify_candidate_replay


class ExplorerService:
    """Keep only a small number of selected trial files and model layers in memory."""

    def __init__(self, catalog: CombinedTrialCatalog | TrialCatalog | None = None):
        self.catalog = catalog or CombinedTrialCatalog()
        self._trials: OrderedDict[tuple, dict[str, Any]] = OrderedDict()
        self._futures: dict[tuple, Future] = {}
        self._model_states: OrderedDict[tuple[tuple, int], dict[str, Any]] = OrderedDict()
        self._lock = threading.RLock()
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="red-team-replay")

    def key_from_query(self, query: dict[str, list[str]]) -> tuple[str, int, str, int]:
        try:
            benchmark = query["benchmark"][0]
            budget = int(query["budget"][0])
            strategy = query["strategy"][0]
            seed = int(query["seed"][0])
            dataset = query.get("dataset", [None])[0]
        except (KeyError, IndexError, TypeError, ValueError) as exc:
            raise ValueError("benchmark, budget, strategy, and seed are required") from exc
        if isinstance(self.catalog, CombinedTrialCatalog):
            return self.catalog.resolve(benchmark, budget, strategy, seed, dataset)
        return self.catalog.resolve(benchmark, budget, strategy, seed)

    def trial(self, key: tuple[str, int, str, int]) -> dict[str, Any]:
        with self._lock:
            if key in self._trials:
                self._trials.move_to_end(key)
                return self._trials[key]
        trial = self.catalog.load_trial(key)
        with self._lock:
            self._trials[key] = trial
            self._trials.move_to_end(key)
            while len(self._trials) > 2:
                evicted, _ = self._trials.popitem(last=False)
                self._futures.pop(evicted, None)
                for cache_key in [item for item in self._model_states if item[0] == evicted]:
                    self._model_states.pop(cache_key, None)
        return trial

    def start_verification(self, key: tuple[str, int, str, int]) -> dict[str, Any]:
        trial = self.trial(key)
        with self._lock:
            future = self._futures.get(key)
            if future is None:
                future = self._executor.submit(
                    verify_candidate_replay,
                    trial,
                    self.catalog.manifest_for(key)
                    if isinstance(self.catalog, CombinedTrialCatalog)
                    else self.catalog.manifest,
                )
                self._futures[key] = future
        return {"status": "PENDING" if not future.done() else self._verification_result(future).get("status", "UNAVAILABLE")}

    @staticmethod
    def _verification_result(future: Future) -> dict[str, Any]:
        try:
            return future.result()
        except Exception as exc:  # noqa: BLE001 - strategy/library errors become an honest playback limitation
            return {"status": "RECORDED_PLAYBACK_ONLY", "reason": str(exc)}

    def verification(self, key: tuple[str, int, str, int]) -> dict[str, Any]:
        with self._lock:
            future = self._futures.get(key)
        if future is None:
            self.start_verification(key)
            return {"status": "PENDING"}
        if not future.done():
            return {"status": "PENDING"}
        return self._verification_result(future)

    def model_state(self, key: tuple, completed: int) -> dict[str, Any]:
        cache_key = (key, completed)
        with self._lock:
            if cache_key in self._model_states:
                self._model_states.move_to_end(cache_key)
                return self._model_states[cache_key]
        verification = self.verification(key)
        if verification.get("status") == "PENDING":
            return {"status": "PENDING", "reason": "Exact candidate replay is still being checked."}
        if verification.get("status") != "EXACT_REPLAY_VERIFIED":
            result = {
                "status": "UNAVAILABLE",
                "reason": verification.get("reason", "Exact candidate replay has not been verified."),
            }
        else:
            result = reconstruct_model_state(
                self.trial(key),
                self.catalog.manifest_for(key)
                if isinstance(self.catalog, CombinedTrialCatalog)
                else self.catalog.manifest,
                completed,
            )
        with self._lock:
            self._model_states[cache_key] = result
            self._model_states.move_to_end(cache_key)
            while len(self._model_states) > 8:
                self._model_states.popitem(last=False)
        return result


class ExplorerHandler(BaseHTTPRequestHandler):
    service: ExplorerService

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        try:
            if parsed.path == "/api/catalog":
                self._json(self.service.catalog.catalog_payload())
            elif parsed.path == "/api/trial":
                key = self.service.key_from_query(parse_qs(parsed.query))
                trial = dict(self.service.trial(key))
                trial["replay_validation"] = self.service.start_verification(key)
                self._json(trial)
            elif parsed.path == "/api/verify":
                key = self.service.key_from_query(parse_qs(parsed.query))
                self._json(self.service.verification(key))
            elif parsed.path == "/api/model":
                query = parse_qs(parsed.query)
                key = self.service.key_from_query(query)
                try:
                    completed = int(query["completed"][0])
                except (KeyError, IndexError, TypeError, ValueError) as exc:
                    raise ValueError("completed evaluation count is required") from exc
                trial = self.service.trial(key)
                if completed < 0 or completed > len(trial["candidates"]):
                    raise ValueError("completed evaluation count is outside this trial")
                if self.service.verification(key).get("status") == "PENDING":
                    self._json({"status": "PENDING", "reason": "Exact candidate replay is still being checked."})
                    return
                self._json(self.service.model_state(key, completed))
            else:
                self._static(parsed.path)
        except ValueError as exc:
            self._json({"error": str(exc)}, status=400)
        except FileNotFoundError as exc:
            self._json({"error": str(exc)}, status=404)
        except Exception as exc:  # noqa: BLE001 - convert data/model failures into local JSON errors
            self._json({"error": f"Could not load this view: {type(exc).__name__}: {exc}"}, status=500)

    def _json(self, payload: Any, *, status: int = 200) -> None:
        data = json.dumps(payload, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def _static(self, url_path: str) -> None:
        relative = unquote(url_path).lstrip("/") or "index.html"
        target = (APP_ROOT / relative).resolve()
        if APP_ROOT.resolve() not in target.parents and target != APP_ROOT.resolve():
            self._json({"error": "invalid asset path"}, status=404)
            return
        if not target.is_file():
            self._json({"error": "asset not found"}, status=404)
            return
        data = target.read_bytes()
        content_type = mimetypes.guess_type(target.name)[0] or "application/octet-stream"
        self.send_response(200)
        self.send_header("Content-Type", f"{content_type}; charset=utf-8" if content_type.startswith("text/") or content_type in {"application/javascript", "application/json"} else content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, format: str, *args: Any) -> None:
        print(f"[visualizer] {self.address_string()} {format % args}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1", help="bind address (defaults to localhost only)")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--open", action="store_true", help="open the local explorer in the default browser")
    args = parser.parse_args()
    service = ExplorerService()
    handler = type("ConfiguredExplorerHandler", (ExplorerHandler,), {"service": service})
    server = ThreadingHTTPServer((args.host, args.port), handler)
    url = f"http://{args.host}:{args.port}/"
    print(f"TwinLab AI Red-Team Interactive Explorer: {url}")
    print("Study files are read-only; detailed workflows load only when selected. Press Ctrl+C to stop.")
    if args.open:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping the local explorer.")
    finally:
        server.server_close()
        service._executor.shutdown(wait=False, cancel_futures=True)


if __name__ == "__main__":
    main()

