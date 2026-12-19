import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

from app.api.v1.experiments import ExperimentDraft
from app.modules.agents.engineering_agent import graph
from app.modules.agents.engineering_agent.parameter_mapping import (
    PARAMETERS,
    Parameter,
    _index,
    map_parameters,
)
from app.modules.agents.engineering_agent.proposals import ProposalError, generate

OBJECTIVE = "Compare braking behavior across road conditions."
URL = "/api/v1/engineering-agent/draft"
SAMPLES = [5.25, 0, 1.2, 1.2]
EXPECTED = {
    "speedKmh": "km/h",
    "initialSpeedKmh": "km/h",
    "targetSpeedKmh": "km/h",
    "leadVehicleSpeedKmh": "km/h",
    "approachSpeedKmh": "km/h",
    "friction": "dimensionless",
    "followingDistanceMeters": "m",
    "targetFollowingDistanceMeters": "m",
    "visibilityMeters": "m",
    "obstacleDistanceMeters": "m",
    "lateralWindSpeedMps": "m/s",
    "lidarPointCloudNoiseStdDevMeters": "m",
}


def test_registry_aliases_and_units():
    assert {p.canonical: p.unit for p in PARAMETERS} == EXPECTED
    for parameter in PARAMETERS:
        assert parameter.aliases
        for alias in parameter.aliases:
            mapped = map_parameters({alias: SAMPLES})
            assert mapped == {parameter.canonical: SAMPLES}
            assert mapped[parameter.canonical] is not SAMPLES


def test_registry_rejects_collisions():
    first = PARAMETERS[0]
    with pytest.raises(ValueError, match="Ambiguous"):
        _index([first, Parameter("other", "m", first.aliases)])
    with pytest.raises(ValueError, match="Repeated"):
        _index([first, first])


def inject_plan(monkeypatch, ranges):
    result = graph.create_experiment_draft(OBJECTIVE)
    result["draft"].update(parameter_ranges=ranges, number_of_runs=7)
    monkeypatch.setattr(graph, "create_experiment_draft", lambda objective: result)


def expanded_plan(monkeypatch):
    inject_plan(
        monkeypatch,
        {
            "vehicle_speed_kmph": [0],
            "Initial Speed (km/h)": [1],
            "target_speed_kmh": [2],
            "Lead_Vehicle_Speed (km/h)": [3],
            "approach_speed [km/h]": [4],
            "road_friction_coefficient": [5],
            "following_distance_m": [6],
            "Following_Distance_Target_m": [7],
            "Visibility Distance [m]": [8],
            "obstacle_distance_m": [9],
            "lateral_wind_speed_mps": [10],
            "Lidar_point_cloud_noise_std_dev (m)": SAMPLES,
        },
    )


def test_v1_round_trip(monkeypatch):
    expanded_plan(monkeypatch)
    draft = generate(OBJECTIVE).draft
    wire = json.loads(draft.model_dump_json(by_alias=True))
    schema = json.loads(
        (
            Path(__file__).resolve().parents[2] / "contracts/api/v1/experiment.schema.json"
        ).read_bytes()
    )
    Draft202012Validator({**schema, "$ref": "#/$defs/ExperimentDraft"}).validate(wire)
    assert ExperimentDraft.model_validate(wire) == draft
    spec = wire["specification"]
    assert spec["executionPlan"] == {"runCount": 7}
    expected = {name: [i] for i, name in enumerate(EXPECTED)}
    expected["lidarPointCloudNoiseStdDevMeters"] = SAMPLES
    assert spec["scenarios"][0]["parameterDefinition"] == expected


@pytest.mark.parametrize(
    "ranges,code",
    [
        *[
            ({"speed_kmh": [1], key: [2]}, "unsupported_parameter")
            for key in (
                "private",
                "speed",
                "speed_mps",
                "sensor_noise_level",
                "visibility",
                "wind_speed",
            )
        ],
        ({"speed_kmh": [1], "vehicle_speed_kmh": [1]}, "duplicate_parameter"),
        ({"speed_kmh": [1], " speed_kmh": [2]}, "invalid_parameter_range"),
        ({}, "invalid_parameter_range"),
        *[
            ({"speed_kmh": values}, "invalid_parameter_range")
            for values in (
                [],
                None,
                {"min": 0, "max": 1},
                [True],
                ["5"],
                [-1],
                [float("nan")],
                [float("inf")],
                [float("-inf")],
                [2**53],
                [2**53 + 1],
            )
        ],
    ],
)
def test_reject_invalid_plan(monkeypatch, ranges, code):
    inject_plan(monkeypatch, ranges)
    with pytest.raises(ProposalError) as caught:
        generate(OBJECTIVE)
    assert caught.value.code == code
    assert "private" not in str(caught.value.errors)


def test_registry_snapshot_acceptance(client, settings, engine, monkeypatch):
    expanded_plan(monkeypatch)
    preview = client.post(URL, json={"objective": OBJECTIVE})
    assert preview.status_code == 200
    draft = preview.json()["draft"]
    spec = draft["specification"]
    assert (
        spec["scenarios"][0]["parameterDefinition"]["lidarPointCloudNoiseStdDevMeters"] == SAMPLES
    )
    assert spec["executionPlan"]["runCount"] == 7
    monkeypatch.setattr(graph, "create_experiment_draft", lambda *_: pytest.fail("replanned"))
    request = {"proposalId": preview.json()["proposalId"], "draft": draft, "accepted": True}
    saved = client.post(URL + "/accept", json=request)
    assert saved.status_code == 201
    assert client.get(saved.headers["location"]).json()["specification"] == spec
    assert saved.json() in client.get("/api/v1/experiments").json()
    replay = client.post(URL + "/accept", json=request)
    assert replay.status_code == 200
    assert replay.json() == saved.json()
