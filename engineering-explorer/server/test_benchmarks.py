import csv
import json

import pytest
from fastapi.testclient import TestClient
from server import benchmarks as b
from server.main import app

client = TestClient(app)
url = "/explorer/api/v1/benchmarks"


def get(**filters):
    response = client.get(url, params=filters)
    assert response.status_code == 200
    return response.json()


def test_published():
    with (
        b.ROOT.parent / "final_visualizations" / "final_comparison.csv"
    ).open() as file:
        for row in csv.DictReader(file):
            data = get(dataset=row.pop("dataset"))
            name = row.pop("model")
            summary = data["summaries"][
                next(k for k, v in b.NAMES.items() if v == name)
            ]
            for metric, value in row.items():
                if value:
                    assert summary[metric] == pytest.approx(float(value))
                else:
                    assert summary[metric] is None


def test_scores():
    for dataset in ("timed", "untimed"):
        for source in get(dataset=dataset)["sources"]:
            doc = json.loads((b.ROOT / source["file"]).read_text(encoding="utf8"))
            model = source["model"]
            summary = get(dataset=dataset, trial=source["trial"], model=model)[
                "summaries"
            ][model]
            expected = doc["summary"]["llm"]
            for metric in (
                "parameter_adherence",
                "condition_adherence",
                "validation_rate",
                "successful_constraint_match_rate",
                "full_constraint_match_rate",
            ):
                assert summary[metric] == expected[metric]
            for category in ("timeout", "other_error", "api_error", "validation_error"):
                assert (
                    summary["errors"].get(category, 0) == expected[category + "_count"]
                )


def test_selection():
    data = get()
    assert len(data["rows"]) == 48
    assert len({r["scenario_id"] for r in data["rows"] if r["mode"] == "baseline"}) == 8
    assert len(get(dataset="untimed")["rows"]) == 16
    assert not get(model=b.B, trial="01")["rows"]
    (item,) = get(model=b.B, trial="02", scenario="S01")["rows"]
    assert "rain" in item["objective"] and item["file"].endswith("_v2_1.json")
    assert get(dataset="heldout")["summaries"][b.B]["parameter_adherence"] is None
    assert get(model=b.C)["summaries"][b.C]["successful_constraint_match_rate"] is None
    assert get(model=b.C)["summaries"][b.C]["errors"]["timeout"] == 6


def test_bad_files(monkeypatch, tmp_path):
    first = get()["sources"][0]
    monkeypatch.setattr(b, "ROOT", tmp_path)
    assert not get()["rows"]
    (tmp_path / first["raw"]).write_text("{")
    assert all(s["unavailable"] for s in get()["sources"])


def test_duplicate(monkeypatch):
    original = b.read_artifact

    def duplicate(name):
        doc = original(name)
        if isinstance(doc, dict):
            doc["evaluations"][1] = doc["evaluations"][0]
        return doc

    monkeypatch.setattr(b, "read_artifact", duplicate)
    assert not get()["rows"]


def test_security():
    for param in ("path", "file", "dataset", "model", "trial"):
        assert client.get(url, params={param: "../.env"}).status_code == 422
    assert client.post(url).status_code == 405
    assert client.delete(url).status_code == 405
    assert "error" not in get()["rows"][0]
