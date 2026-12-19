"""Read only the published trial selection and one separate historical trial."""

import json
from collections import Counter
from pathlib import Path
from statistics import mean
from typing import Literal

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field, FiniteFloat

router = APIRouter()
ROOT = Path(__file__).resolve().parents[2] / "backend" / "benchmarks" / "results"
A = "gemini-3.1-flash-lite"
B = "gemini-3.5-flash-lite"
C = "gemini-3.5-flash"
NAMES = {
    "deterministic": "Baseline",
    A: "Gemini 3.1 Flash Lite",
    B: "Gemini 3.5 Flash Lite",
    C: "Gemini 3.5 Flash",
}
# First listed trial supplies the one baseline per scenario, as in visualize_final_results.
CATALOG = {
    "timed": [(A, "01"), (A, "02"), (B, "02"), (B, "03"), (C, "01")],
    "heldout": [(A, "01"), (B, "01")],
    "untimed": [(B, "01")],
}


class Score(BaseModel):
    model_config = ConfigDict(strict=True)
    scenario_id: str
    mode: Literal["baseline", "llm"]
    model: str
    success: bool
    valid: bool
    response_time_seconds: FiniteFloat | None = Field(default=None, ge=0)
    all_constraints_matched: bool
    parameter_adherence: FiniteFloat | None = Field(default=None, ge=0, le=1)
    condition_adherence: FiniteFloat | None = Field(default=None, ge=0, le=1)
    error_category: (
        Literal["timeout", "api_error", "validation_error", "other_error"] | None
    ) = None


class Detail(BaseModel):
    model_config = ConfigDict(strict=True)
    scenario_id: str
    mode: Literal["baseline", "llm"]
    model: str
    scenario_name: str
    objective: str
    success: bool
    valid: bool


def read_artifact(name):
    path = ROOT / name
    if path.resolve(strict=True).parent != ROOT or path.is_symlink():
        raise ValueError
    return json.loads(path.read_text(encoding="utf-8"))


def load_trial(source):
    raw = read_artifact(source["raw"])
    held = source["dataset"] == "heldout"
    if held:
        scores = raw
    else:
        doc = read_artifact(source["file"])
        if (
            not isinstance(doc, dict)
            or doc["source"] != source["raw"]
            or doc["evaluator_version"] != "2.1"
        ):
            raise ValueError
        scores = doc["evaluations"]
    if not isinstance(raw, list) or not isinstance(scores, list):
        raise TypeError
    details = {}
    for item in raw:
        detail = Detail.model_validate(item)
        details[detail.scenario_id, detail.mode] = detail
    ids = ["H01", "H02", "H03"] if held else [f"S{i:02d}" for i in range(1, 9)]
    expected = {(sid, mode) for sid in ids for mode in ("baseline", "llm")}
    if set(details) != expected or len(raw) != len(expected):
        raise ValueError
    rows = []
    for item in scores:
        score = Score.model_validate(item)
        key = score.scenario_id, score.mode
        expected.remove(key)
        detail = details[key]
        baseline = score.mode == "baseline"
        if score.model != ("deterministic" if baseline else source["model"]) or (
            score.model,
            score.success,
            score.valid,
        ) != (detail.model, detail.success, detail.valid):
            raise ValueError
        if baseline and not source["baseline"]:
            continue
        row = score.model_dump()
        if not score.success and not score.error_category:
            row["error_category"] = (
                "api_error" if item.get("error") == "GoogleAPIError" else "unclassified"
            )
        rows.append(
            {
                **row,
                "name": detail.scenario_name,
                "objective": detail.objective,
                "file": source["file"],
                "trial": source["trial"],
            }
        )
    if expected:
        raise ValueError
    return rows


def summarize(rows):
    successes = [r for r in rows if r["success"]]

    def average(group, key):
        values = [r[key] for r in group]
        return mean(values) if values and None not in values else None

    return {
        "attempts": len(rows),
        "successful": len(successes),
        "failed": len(rows) - len(successes),
        "execution_success_rate": average(rows, "success"),
        "validation_rate": average(rows, "valid"),
        "parameter_adherence": average(rows, "parameter_adherence"),
        "condition_adherence": average(rows, "condition_adherence"),
        "full_constraint_match_rate": average(rows, "all_constraints_matched"),
        "successful_constraint_match_rate": average(
            successes, "all_constraints_matched"
        ),
        "successful_average_response_time_seconds": average(
            successes, "response_time_seconds"
        ),
        "errors": Counter(r["error_category"] for r in rows if not r["success"]),
    }


@router.get("/explorer/api/v1/benchmarks")
def benchmarks(
    request: Request,
    dataset: Literal["timed", "heldout", "untimed"] = "timed",
    model: str = "",
    trial: str = "",
    scenario: str = "",
):
    if set(request.query_params) - {"dataset", "model", "trial", "scenario"}:
        raise HTTPException(422, "Unknown filter")
    sources, rows = [], []
    for index, (code, number) in enumerate(CATALOG[dataset]):
        slug = code.replace(".", "_").replace("-", "_")
        stem = (
            slug + ("_" if dataset == "untimed" else f"_{dataset}_") + "trial_" + number
        )
        raw = stem + ".json"
        held = dataset == "heldout"
        source = {
            "dataset": dataset,
            "model": code,
            "trial": number,
            "raw": raw,
            "baseline": index == 0,
            "file": raw if held else stem + "_evaluation_v2_1.json",
            "evaluator": "Held-out scorer (unversioned)" if held else "2.1",
        }
        sources.append(source)
        try:
            rows.extend(load_trial(source))
        except (OSError, ValueError, KeyError, TypeError, RecursionError):
            source["unavailable"] = True

    scenarios = {r["scenario_id"]: r["name"] for r in rows}
    trials = sorted({s["trial"] for s in sources})
    models = {
        k: v
        for k, v in NAMES.items()
        if k == "deterministic" or any(s["model"] == k for s in sources)
    }
    if (model and model not in models) or (trial and trial not in trials):
        raise HTTPException(422, "Invalid filter")
    selected = [
        r
        for r in rows
        if (not model or r["model"] == model)
        and (not trial or r["trial"] == trial)
        and (not scenario or r["scenario_id"] == scenario)
    ]
    summaries = {
        key: summarize(group)
        for key in models
        if (group := [r for r in selected if r["model"] == key])
    }
    return {
        "sources": sources,
        "scenarios": dict(sorted(scenarios.items())),
        "models": models,
        "trials": trials,
        "rows": selected,
        "summaries": summaries,
    }
