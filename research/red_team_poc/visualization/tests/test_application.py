"""Local HTTP application and static interface checks."""

from __future__ import annotations

import json
import threading
from collections.abc import Iterator
from http.server import ThreadingHTTPServer
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import urlopen

import pytest

from research.red_team_poc.visualization.src.interactive.catalog import (
    APP_ROOT,
    CombinedTrialCatalog,
    TrialCatalog,
)
from research.red_team_poc.visualization.src.interactive.server import (
    ExplorerHandler,
    ExplorerService,
)


@pytest.fixture(scope="module")
def catalog() -> TrialCatalog:
    return TrialCatalog()


@pytest.fixture(scope="module")
def application() -> Iterator[str]:
    catalog = CombinedTrialCatalog()
    service = ExplorerService(catalog)
    handler = type(
        "TestExplorerHandler",
        (ExplorerHandler,),
        {"service": service, "log_message": lambda *_args: None},
    )
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)
        service._executor.shutdown(wait=True, cancel_futures=True)


def get_json(application: str, route: str) -> dict:
    with urlopen(f"{application}{route}", timeout=10) as response:
        return json.loads(response.read())


def trial_query(strategy: str, benchmark: str = "linear", dataset: str = "final_30_paired_seed_v1") -> str:
    return urlencode(
        {"dataset": dataset, "benchmark": benchmark, "budget": 20, "strategy": strategy, "seed": 202801}
    )


def test_application_serves_initial_shell_and_validated_selector_catalog(application: str) -> None:
    with urlopen(f"{application}/", timeout=10) as response:
        page = response.read().decode("utf-8")
    catalog = get_json(application, "/api/catalog")

    assert "TwinLab AI" in page
    assert 'id="strategy"' in page
    assert 'id="iteration"' in page
    assert 'id="jump-start"' in page
    assert 'id="jump-end"' in page
    assert 'id="sync-playback"' in page
    assert "combined_main_study" in page
    assert 'id="mode-compare"' in page
    assert catalog["completed_trials"] == 1890
    assert set(catalog["strategies"]) == {
        "random", "grid", "sobol", "latin_hypercube",
        "gpc_uncertainty", "gpc_boundary", "rf_uncertainty",
        "rf_boundary", "adaptive_boundary_refinement",
    }


def test_experiment_switching_and_comparison_load_recorded_trajectories(application: str) -> None:
    random_trial = get_json(application, f"/api/trial?{trial_query('random')}")
    grid_trial = get_json(application, f"/api/trial?{trial_query('grid')}")

    assert random_trial["key"]["strategy"] == "random"
    assert grid_trial["key"]["strategy"] == "grid"
    assert [item["sequence"] for item in random_trial["candidates"]] == list(range(1, 21))
    assert [item["sequence"] for item in grid_trial["candidates"]] == list(range(1, 21))
    assert random_trial["candidates"] != grid_trial["candidates"]


def test_extension_trial_and_cross_dataset_strategy_selection(application: str) -> None:
    trial = get_json(application, f"/api/trial?{trial_query('sobol', dataset='space_filling_extension_v1')}")
    assert trial["dataset"] == "space_filling_extension_v1"
    assert trial["key"]["strategy"] == "sobol"
    assert len(trial["candidates"]) == 20


def test_benchmark_comparison_pairs_linear_and_nonlinear_for_same_selection(application: str) -> None:
    linear_trial = get_json(application, f"/api/trial?{trial_query('gpc_boundary', 'linear')}")
    nonlinear_trial = get_json(application, f"/api/trial?{trial_query('gpc_boundary', 'nonlinear')}")

    assert linear_trial["key"]["strategy"] == nonlinear_trial["key"]["strategy"]
    assert linear_trial["key"]["benchmark"] == "linear"
    assert nonlinear_trial["key"]["benchmark"] == "nonlinear"
    assert (linear_trial["key"]["budget"], linear_trial["key"]["seed"]) == (
        nonlinear_trial["key"]["budget"],
        nonlinear_trial["key"]["seed"],
    )


def test_invalid_selection_returns_a_clear_client_error(application: str) -> None:
    with pytest.raises(HTTPError) as error:
        urlopen(f"{application}/api/trial?{trial_query('missing')}", timeout=10)

    assert error.value.code == 400
    assert "invalid experiment configuration" in json.loads(error.value.read())["error"]


def test_interface_exposes_playback_candidate_and_comparison_controls() -> None:
    html = (APP_ROOT / "index.html").read_text(encoding="utf-8")
    javascript = (APP_ROOT / "scripts" / "app.js").read_text(encoding="utf-8")

    for element_id in (
        "play", "restart", "previous", "next", "iteration", "candidate-select",
        "compare-enabled", "compare-mode", "dataset", "compare-dataset",
    ):
        assert f'id="{element_id}"' in html
    assert "function loadComparison" in javascript
    assert 'value="benchmark">Benchmark (Linear vs Nonlinear)' in html
    assert 'if (control.compareMode.value === "benchmark")' in javascript
    assert 'params.get("compare_mode")' in javascript
    assert 'params.get("compare_benchmark")' in javascript
    assert 'control.iteration.addEventListener("input"' in javascript
    assert '$("#play").addEventListener("click"' in javascript
