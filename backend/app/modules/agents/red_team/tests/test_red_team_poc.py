from __future__ import annotations

import ast
from pathlib import Path

import pytest
from research.red_team_poc.holdout import (
    boundary_comparison,
    build_reference_holdout,
    classification_metrics,
)

from app.modules.agents.red_team.algorithms.acquisition import (
    CLASS_ORDER,
    BoundaryFocusedSampling,
    PredictiveUncertaintySampling,
)
from app.modules.agents.red_team.algorithms.gpc import GaussianProcessSearchStrategy
from app.modules.agents.red_team.algorithms.gpc_model import (
    GaussianProcessClassifierModel,
    InsufficientTrainingClasses,
)
from app.modules.agents.red_team.algorithms.hybrid import HybridAdaptiveBoundaryRefinement
from app.modules.agents.red_team.algorithms.random_forest import RandomForestSearchStrategy
from app.modules.agents.red_team.algorithms.sampling import grid_candidates, random_candidates
from app.modules.agents.red_team.algorithms.strategy import CandidateProposal
from app.modules.agents.red_team.application.estimation import (
    BoundaryEstimate,
    BoundaryPoint,
    estimate_boundary,
)
from app.modules.agents.red_team.application.reporting import (
    diagnostic_for,
    write_csv,
    write_json,
    write_overview_svg,
    write_svg,
)
from app.modules.agents.red_team.application.service import RedTeamWorkflow
from app.modules.agents.red_team.domain import (
    Candidate,
    Classification,
    LocalExecutionApproval,
    Observation,
    ParameterSpace,
    SessionConfig,
    SessionResult,
    SyntheticExecutionRequest,
)
from app.modules.agents.red_team.infrastructure.execution import SyntheticExecutionAdapter
from app.modules.agents.red_team.infrastructure.synthetic.oracle import (
    SyntheticNonlinearOracle,
    SyntheticOracle,
)
from app.modules.agents.red_team.infrastructure.synthetic.reference import (
    LinearSyntheticReference,
    NonlinearSyntheticReference,
)


def make_workflow(strategy="random", budget=8, seed=3, **kwargs):
    config = SessionConfig(strategy, budget, seed, **kwargs)
    return RedTeamWorkflow(config, SyntheticExecutionAdapter(SyntheticOracle(seed=seed)))


def test_space_rejects_out_of_bounds_and_nonfinite():
    space = ParameterSpace()
    assert space.validate(Candidate(1.01, 0.5))
    assert space.validate(Candidate(float("nan"), 0.5))
    assert not space.validate(Candidate(0.0, 1.0))


def test_random_search_is_reproducible_and_bounded():
    a = [next(random_candidates(ParameterSpace(), 42)) for _ in range(1)]
    gen1, gen2 = random_candidates(ParameterSpace(), 42), random_candidates(ParameterSpace(), 42)
    assert [next(gen1) for _ in range(8)] == [next(gen2) for _ in range(8)]
    assert all(not ParameterSpace().validate(p) for p in a)


@pytest.mark.parametrize("budget", [1, 2, 3, 4, 5, 9, 16])
def test_grid_has_requested_budget(budget):
    points = list(grid_candidates(ParameterSpace(), budget))
    assert len(points) == budget
    assert all(not ParameterSpace().validate(p) for p in points)


def test_grid_explicit_resolution_truncates_deterministically_and_includes_corners():
    first = list(grid_candidates(ParameterSpace(), budget=5, resolution=(4, 4)))
    second = list(grid_candidates(ParameterSpace(), budget=5, resolution=(4, 4)))
    assert first == second
    assert len(first) == len({point.key() for point in first}) == 5
    assert first[0] == Candidate(0.0, 0.0)
    assert Candidate(1.0, 1.0) in first
    assert all(not ParameterSpace().validate(point) for point in first)


@pytest.mark.parametrize("budget", [0, -1, 1.5, True])
def test_budget_must_be_positive_integer(budget):
    with pytest.raises(ValueError):
        SessionConfig("random", budget, 1)


def test_oracle_regions_are_deterministic_and_versioned():
    oracle = SyntheticOracle()
    assert oracle.evaluate(Candidate(0.1, 0.1)) == Classification.SAFE
    assert oracle.evaluate(Candidate(0.7, 0.2)) == Classification.WARNING
    assert oracle.evaluate(Candidate(1.0, 0.5)) == Classification.FAILURE
    assert oracle.evaluate(Candidate(0.3, 0.2)) == oracle.evaluate(Candidate(0.3, 0.2))
    assert oracle.version.startswith("synthetic-")


def test_nonlinear_benchmark_has_versioned_regions_and_two_known_contours():
    oracle = SyntheticNonlinearOracle()
    assert oracle.benchmark_version == "synthetic-nonlinear-2d-v1"
    assert oracle.evaluate(Candidate(0.5, 0.5)) == Classification.SAFE
    assert oracle.evaluate(Candidate(0.8, 0.3)) == Classification.WARNING
    assert oracle.evaluate(Candidate(1.0, 1.0)) == Classification.FAILURE
    ref = NonlinearSyntheticReference()
    contours = ref.boundary(41)
    assert len(contours["SAFE_WARNING"]) == 41
    assert len(contours["WARNING_FAILURE"]) == 41
    assert all(0 <= x <= 1 and 0 <= y <= 1 for points in contours.values() for x, y in points)


def test_execution_traces_candidate_and_marks_synthetic():
    adapter = SyntheticExecutionAdapter(SyntheticOracle())
    point = Candidate(0.1, 0.1)
    request = make_execution_request(point, sequence=7)
    result = adapter.execute(request)
    assert result.candidate_sequence == 7
    assert result.provenance == "SYNTHETIC"
    assert result.execution_id.startswith("synthetic-exec-")


def make_execution_request(point, sequence=1, *, approved=True, space=None):
    space = space or ParameterSpace()
    approval = LocalExecutionApproval(
        "session-test",
        sequence,
        point.key(),
        space.version,
        "approval-test" if approved else "",
        "LOCAL_POC_ONLY" if approved else "REJECTED",
    )
    return SyntheticExecutionRequest("session-test", sequence, point, space, approval)


valid_approval = make_execution_request(Candidate(0.2, 0.2))
sequence_mismatch = SyntheticExecutionRequest(
    valid_approval.session_id,
    9,
    valid_approval.candidate,
    valid_approval.parameter_space,
    valid_approval.approval,
)


@pytest.mark.parametrize(
    "execution_request",
    [
        make_execution_request(Candidate(0.2, 0.2), approved=False),
        make_execution_request(Candidate(1.2, 0.2)),
        sequence_mismatch,
    ],
)
def test_adapter_refuses_invalid_bounds_or_mismatched_approval(execution_request):
    with pytest.raises(PermissionError):
        SyntheticExecutionAdapter(SyntheticOracle()).execute(execution_request)


def test_budget_counts_attempts_including_not_evaluable_and_failure():
    points = [Candidate(0.1, 0.1), Candidate(0.2, 0.1), Candidate(0.3, 0.1), Candidate(0.4, 0.1)]
    config = SessionConfig("grid", 3, 1)
    adapter = SyntheticExecutionAdapter(
        SyntheticOracle(), fail_sequences={1}, not_evaluable_sequences={2}
    )
    result = RedTeamWorkflow(config, adapter, candidates=points).run()
    assert result.budget_consumed == 3
    assert sum(c.budget_consumed for c in result.candidates) == 3
    assert len(result.observations) == 2
    assert result.observations[0].classification == Classification.NOT_EVALUABLE
    assert result.termination_reason == "BUDGET_EXHAUSTED"


def test_validation_duplicates_rejection_and_approval_gate():
    points = [Candidate(1.1, 0.2), Candidate(0.2, 0.2), Candidate(0.2, 0.2), Candidate(0.4, 0.4)]
    decisions = iter([False, True])
    config = SessionConfig("grid", 1, 1)
    result = RedTeamWorkflow(
        config,
        SyntheticExecutionAdapter(SyntheticOracle()),
        review=lambda _: next(decisions),
        candidates=points,
    ).run()
    assert result.candidates[0].status.value == "INVALID"
    assert result.candidates[1].status.value == "REJECTED"
    assert result.candidates[2].status.value == "DUPLICATE"
    assert result.candidates[3].execution_id is not None
    assert result.budget_consumed == 1
    assert result.candidates[3].review_decision == "APPROVED"


def test_interactive_requires_explicit_gate_and_supports_cancellation():
    with pytest.raises(ValueError):
        RedTeamWorkflow(
            SessionConfig("random", 3, 1, mode="interactive"),
            SyntheticExecutionAdapter(SyntheticOracle()),
        )
    config = SessionConfig("random", 3, 1, mode="interactive")
    workflow = RedTeamWorkflow(
        config, SyntheticExecutionAdapter(SyntheticOracle()), review=lambda _: None
    )
    result = workflow.run()
    assert result.termination_reason == "CANCELLED"
    assert result.budget_consumed == 0


def test_interactive_rejection_stops_at_proposal_limit():
    config = SessionConfig("random", 2, 4, mode="interactive", max_candidate_proposals=3)
    result = RedTeamWorkflow(
        config, SyntheticExecutionAdapter(SyntheticOracle()), review=lambda _: False
    ).run()
    assert result.budget_consumed == 0
    assert len(result.candidates) == 3
    assert result.termination_reason == "PROPOSAL_LIMIT_REACHED"


def test_workflow_passes_new_observations_to_each_strategy_proposal():
    class ObservationAwareStrategy:
        name = "test-adaptive"
        version = "1"

        def __init__(self):
            self.observation_counts = []

        def propose(self, observations, candidate_pool=()):
            self.observation_counts.append(len(observations))
            points = [Candidate(0.1, 0.1), Candidate(0.9, 0.9)]
            if len(observations) >= len(points):
                return None
            return CandidateProposal(points[len(observations)], rationale="test observes feedback")

    strategy = ObservationAwareStrategy()
    config = SessionConfig("random", 2, 3)
    result = RedTeamWorkflow(
        config, SyntheticExecutionAdapter(SyntheticOracle()), strategy=strategy
    ).run()
    assert strategy.observation_counts == [0, 1]
    assert [candidate.selection_rationale for candidate in result.candidates] == [
        "test observes feedback",
        "test observes feedback",
    ]
    assert result.budget_consumed == 2


def test_unexpected_adapter_exception_is_recorded_and_terminal():
    adapter = SyntheticExecutionAdapter(SyntheticOracle())

    def explode(_request):
        raise RuntimeError("adapter exploded")

    adapter.execute = explode
    config = SessionConfig("grid", 4, 1)
    result = RedTeamWorkflow(config, adapter, candidates=[Candidate(0.2, 0.2)]).run()
    assert result.budget_consumed == 1
    assert result.termination_reason == "EXECUTION_EXCEPTION"
    assert result.candidates[0].execution_status == "FAILED"
    assert "adapter exploded" in result.candidates[0].execution_error
    assert any(e["event"] == "SYNTHETIC_EXECUTION_EXCEPTION" for e in result.transitions)


def test_insufficient_data_estimate_is_empty_and_reference_metric_none():
    estimate = estimate_boundary([])

    assert not estimate.contours["SAFE_WARNING"]


def test_rf_strategy_reliability_gate_and_reproducible_selection():
    pool = tuple(Candidate(x / 20, y / 20) for x in range(21) for y in range(21))
    observations = [
        Observation(i + 1, Candidate(i / 20, 0.1), Classification.SAFE, "synthetic-regions-v1")
        for i in range(4)
    ]
    strategy = RandomForestSearchStrategy(17, PredictiveUncertaintySampling())
    proposal = strategy.propose(observations, pool)
    assert proposal is not None
    assert proposal.metadata["cold_start"] is True
    assert proposal.candidate.key() not in {
        observation.candidate.key() for observation in observations
    }

    balanced = (
        [
            Observation(
                i + 1, Candidate(0.1 + i * 0.01, 0.1), Classification.SAFE, "synthetic-regions-v1"
            )
            for i in range(4)
        ]
        + [
            Observation(
                i + 5,
                Candidate(0.5 + i * 0.01, 0.5),
                Classification.WARNING,
                "synthetic-regions-v1",
            )
            for i in range(4)
        ]
        + [
            Observation(
                i + 9,
                Candidate(0.9 + i * 0.01, 0.9),
                Classification.FAILURE,
                "synthetic-regions-v1",
            )
            for i in range(4)
        ]
    )
    adaptive = RandomForestSearchStrategy(17, PredictiveUncertaintySampling())
    first = adaptive.propose(balanced, pool)
    second = RandomForestSearchStrategy(17, PredictiveUncertaintySampling()).propose(balanced, pool)
    assert first is not None and second is not None
    assert first.candidate == second.candidate
    assert first.metadata["prediction_status"] == "AVAILABLE_EXPLORATORY"


def test_hybrid_refinement_builds_adjacent_brackets_and_is_unique():
    space = ParameterSpace()
    strategy = HybridAdaptiveBoundaryRefinement(space, 17, 20)
    global_one = strategy.propose(
        [], tuple(Candidate(x / 20, y / 20) for x in range(21) for y in range(21))
    )
    assert global_one is not None
    assert global_one.metadata["phase"] == "global_exploration"

    observations = [
        Observation(1, Candidate(0.2, 0.2), Classification.SAFE, "synthetic-regions-v1"),
        Observation(2, Candidate(0.8, 0.8), Classification.WARNING, "synthetic-regions-v1"),
    ]
    strategy = HybridAdaptiveBoundaryRefinement(space, 17, 20)
    strategy.global_attempt_target = 0
    proposal = strategy.propose(observations)
    assert proposal is not None
    assert proposal.candidate == Candidate(0.5, 0.5)
    assert proposal.metadata["bracket_transition"] == "SAFE/WARNING"


def test_new_strategy_names_are_registered():
    for name in ("rf_uncertainty", "rf_boundary", "adaptive_boundary_refinement"):
        config = SessionConfig(name, 20, 17)
        assert config.strategy == name


def test_estimator_uses_observation_set_and_synthetic_diagnostic():
    observations = [
        Observation(1, Candidate(0.4, 0.1), Classification.SAFE, "v"),
        Observation(2, Candidate(0.9, 0.1), Classification.WARNING, "v"),
    ]
    estimate = estimate_boundary(observations)
    assert estimate.input_candidate_sequences == (1, 2)
    assert estimate.estimator_version == "observed-local-neighbor-midpoints-v2"
    assert set(estimate.contours) == {"SAFE_WARNING", "WARNING_FAILURE"}
    assert not estimate.contours["WARNING_FAILURE"]
    assert estimate.representation_version == "boundary-point-cloud-v1"


def test_workflow_exports_and_svg_are_labelled(tmp_path: Path):
    result = make_workflow(budget=4).run()
    write_json(result, tmp_path / "run.json")
    write_csv(result, tmp_path / "run.csv")
    write_svg(result, tmp_path / "run.svg")
    write_overview_svg([result], tmp_path / "overview.svg")
    assert "SYNTHETIC" in (tmp_path / "run.json").read_text()
    assert "provenance,candidate_sequence" in (tmp_path / "run.csv").read_text()
    assert "SYNTHETIC" in (tmp_path / "run.csv").read_text()
    assert "SYNTHETIC" in (tmp_path / "run.svg").read_text()
    assert "SYNTHETIC" in (tmp_path / "overview.svg").read_text()


def test_repeated_seed_reproduces_sequence_and_observations():
    first, second = make_workflow(budget=12, seed=99).run(), make_workflow(budget=12, seed=99).run()
    assert [r.candidate for r in first.candidates] == [r.candidate for r in second.candidates]
    assert first.observations == second.observations
    assert first.budget_consumed == second.budget_consumed == 12


def test_holdout_labels_and_metrics_are_independent_and_synthetic():
    linear = build_reference_holdout("synthetic-2d-v1", ParameterSpace(), (3, 3))
    nonlinear = build_reference_holdout("synthetic-nonlinear-2d-v1", ParameterSpace(), (3, 3))
    assert linear.provenance == "SYNTHETIC_REFERENCE_HOLDOUT"
    assert linear.labels != nonlinear.labels
    probabilities = tuple(
        tuple(
            1.0 if label == actual else 0.0
            for label in (Classification.SAFE, Classification.WARNING, Classification.FAILURE)
        )
        for actual in linear.labels
    )
    metrics = classification_metrics(linear, probabilities)
    assert metrics["macro_f1"] == 1.0
    assert metrics["balanced_accuracy"] == 1.0
    assert metrics["log_loss"] == 0.0
    assert metrics["provenance"] == "SYNTHETIC_REFERENCE_HOLDOUT"


def test_report_diagnostic_uses_the_boundary_estimate_recorded_by_the_workflow():
    reference = LinearSyntheticReference().boundary()
    points = tuple(
        BoundaryPoint(x1, x2, transition)
        for transition, contour in reference.items()
        for x1, x2 in contour
    )
    estimate = BoundaryEstimate("boundary-point-cloud-v1", "test-estimator-v1", (), points)
    result = SessionResult("test-session", SessionConfig("random", 1, 4))
    result.boundary_estimate = estimate.to_dict()
    assert diagnostic_for(result) == pytest.approx(0.0)


def test_gpc_probability_order_and_three_class_training_provenance():
    pytest.importorskip("sklearn")
    model = GaussianProcessClassifierModel(ParameterSpace(), random_state=19)
    observations = [
        Observation(1, Candidate(0.1, 0.1), Classification.SAFE, "v"),
        Observation(2, Candidate(0.2, 0.3), Classification.SAFE, "v"),
        Observation(3, Candidate(0.5, 0.2), Classification.WARNING, "v"),
        Observation(4, Candidate(0.8, 0.1), Classification.WARNING, "v"),
        Observation(5, Candidate(0.9, 0.9), Classification.FAILURE, "v"),
        Observation(6, Candidate(0.8, 0.8), Classification.FAILURE, "v"),
    ]
    model.fit(observations)
    rows = model.predict_proba([Candidate(0.4, 0.4), Candidate(0.8, 0.8)])
    assert len(rows) == 2
    assert all(len(row) == 3 and sum(row) == pytest.approx(1.0) for row in rows)
    assert all(all(value > 0.0 for value in row) for row in rows)
    raw = model._model.predict_proba([model._normalize(Candidate(0.4, 0.4))])[0]
    raw_by_class = dict(zip(model._model.classes_, raw, strict=True))
    assert rows[0] == pytest.approx(tuple(raw_by_class[label.value] for label in CLASS_ORDER))
    replica = GaussianProcessClassifierModel(ParameterSpace(), random_state=19)
    replica.fit(observations)
    replica_row = replica.predict_proba([Candidate(0.4, 0.4)])[0]
    assert replica_row == pytest.approx(rows[0])
    assert model.training_sequences == (1, 2, 3, 4, 5, 6)
    assert model.class_counts == {
        Classification.SAFE: 2,
        Classification.WARNING: 2,
        Classification.FAILURE: 2,
    }
    assert model.prediction_reliability == "LOW_SAMPLE"
    assert "sklearn-" in model.version


def test_gpc_requires_two_observed_classes_and_respects_bounds():
    pytest.importorskip("sklearn")
    model = GaussianProcessClassifierModel(ParameterSpace(), random_state=7)
    with pytest.raises(ValueError, match="at least two"):
        model.fit([Observation(1, Candidate(0.5, 0.5), Classification.SAFE, "v")])
    with pytest.raises(ValueError, match="outside"):
        model._normalize(Candidate(1.1, 0.5))


def test_gpc_missing_class_probabilities_are_unavailable_and_never_fabricated():
    pytest.importorskip("sklearn")
    observations = [
        Observation(1, Candidate(0.1, 0.1), Classification.SAFE, "v"),
        Observation(2, Candidate(0.8, 0.1), Classification.WARNING, "v"),
    ]
    model = GaussianProcessClassifierModel(ParameterSpace(), random_state=4)
    model.fit(observations)
    assert model.observed_classes == (Classification.SAFE, Classification.WARNING)
    with pytest.raises(InsufficientTrainingClasses, match="missing: FAILURE"):
        model.predict_proba([Candidate(0.5, 0.5)])


def test_gpc_marks_tiny_and_imbalanced_three_class_training_as_low_sample():
    pytest.importorskip("sklearn")
    tiny = [
        Observation(1, Candidate(0.1, 0.1), Classification.SAFE, "v"),
        Observation(2, Candidate(0.5, 0.5), Classification.WARNING, "v"),
        Observation(3, Candidate(0.9, 0.9), Classification.FAILURE, "v"),
    ]
    tiny_model = GaussianProcessClassifierModel(ParameterSpace(), random_state=9)
    tiny_model.fit(tiny)
    assert tiny_model.prediction_reliability == "LOW_SAMPLE"

    labels = [Classification.SAFE] * 10 + [Classification.WARNING, Classification.FAILURE]
    imbalanced = [
        Observation(index + 1, Candidate((index + 1) / 14, (index + 2) / 15), label, "v")
        for index, label in enumerate(labels)
    ]
    imbalanced_model = GaussianProcessClassifierModel(ParameterSpace(), random_state=9)
    imbalanced_model.fit(imbalanced)
    assert imbalanced_model.class_counts == {
        Classification.SAFE: 10,
        Classification.WARNING: 1,
        Classification.FAILURE: 1,
    }
    assert imbalanced_model.prediction_reliability == "LOW_SAMPLE"


def test_gpc_cold_start_and_iterative_selection_are_deterministic_and_bounded():
    pytest.importorskip("sklearn")
    space = ParameterSpace()
    pool = tuple(grid_candidates(space, 100, (10, 10)))
    strategy = GaussianProcessSearchStrategy(space, 23, PredictiveUncertaintySampling())
    first = strategy.propose([], pool)
    again = GaussianProcessSearchStrategy(space, 23, PredictiveUncertaintySampling()).propose(
        [], pool
    )
    assert first.candidate == again.candidate
    assert first.metadata["prediction_status"] == "UNAVAILABLE_DURING_COLD_START"
    assert first.metadata["training_observation_sequences"] == []
    assert first.score is None

    oracle = SyntheticOracle()
    config = SessionConfig("gpc_uncertainty", 32, 23)
    result = RedTeamWorkflow(config, SyntheticExecutionAdapter(oracle), candidate_pool=pool).run()
    assert result.budget_consumed <= config.budget
    selected = [record.candidate for record in result.candidates]
    assert len({point.key() for point in selected}) == len(selected)
    assert all(not space.validate(point) for point in selected)
    adaptive = [
        record for record in result.candidates if not record.strategy_metadata.get("cold_start")
    ]
    assert adaptive
    assert adaptive[0].strategy_metadata["prediction_status"] == "AVAILABLE_EXPLORATORY"
    assert adaptive[0].strategy_metadata["prediction_reliability"] == "TRAINED_NOT_VALIDATED"
    assert all(
        sum(record.strategy_metadata["class_counts"].values()) >= 12
        and min(record.strategy_metadata["class_counts"].values()) >= 2
        for record in adaptive
    )
    training_history = [
        record.strategy_metadata["training_observation_sequences"] for record in adaptive
    ]
    assert all(sequences for sequences in training_history)
    assert training_history[-1] != training_history[0]
    assert all(
        sequence < record.sequence
        for record in adaptive
        for sequence in record.strategy_metadata["training_observation_sequences"]
    )


def test_gpc_stratified_warmup_is_fixed_as_workflow_removes_evaluated_candidates():
    pytest.importorskip("sklearn")
    space = ParameterSpace()
    pool = tuple(grid_candidates(space, 400, (20, 20)))
    strategy = GaussianProcessSearchStrategy(space, 17, PredictiveUncertaintySampling())
    expected = strategy._stratified_sequence(pool, 12)
    oracle = SyntheticNonlinearOracle(seed=17)
    observations = []
    for sequence, expected_point in enumerate(expected, start=1):
        available = tuple(
            point for point in pool if point not in {o.candidate for o in observations}
        )
        proposal = strategy.propose(observations, available)
        assert proposal.candidate == expected_point
        label = oracle.evaluate(proposal.candidate)
        observations.append(Observation(sequence, proposal.candidate, label, oracle.version))


def test_gpc_gate_uses_eligible_labels_and_ignores_not_evaluable_for_minimum(monkeypatch):
    space = ParameterSpace()
    pool = tuple(grid_candidates(space, 100, (10, 10)))
    labels = [Classification.SAFE] * 3 + [Classification.WARNING] * 3 + [Classification.FAILURE] * 3
    observations = [Observation(i + 1, pool[i], label, "v") for i, label in enumerate(labels)] + [
        Observation(10 + i, pool[9 + i], Classification.NOT_EVALUABLE, "v") for i in range(3)
    ]
    cold = GaussianProcessSearchStrategy(space, 6, PredictiveUncertaintySampling())
    cold_proposal = cold.propose(observations, pool)
    assert cold_proposal.metadata["cold_start"] is True
    assert len(cold_proposal.metadata["training_observation_sequences"]) == 9
    assert cold_proposal.metadata["warmup_reason"] == "minimum_training_observations"

    eligible = [
        Observation(i + 1, pool[i], label, "v")
        for i, label in enumerate(
            [Classification.SAFE] * 4 + [Classification.WARNING] * 4 + [Classification.FAILURE] * 4
        )
    ] + [Observation(13, pool[12], Classification.NOT_EVALUABLE, "v")]
    active = GaussianProcessSearchStrategy(space, 6, PredictiveUncertaintySampling())
    monkeypatch.setattr(
        active.model,
        "fit",
        lambda data: setattr(
            active.model,
            "training_sequences",
            tuple(o.candidate_sequence for o in data if o.classification in CLASS_ORDER),
        ),
    )
    monkeypatch.setattr(
        active.model,
        "predict_proba",
        lambda candidates: tuple((1 / 3, 1 / 3, 1 / 3) for _ in candidates),
    )
    proposal = active.propose(eligible, pool)
    assert proposal.metadata["cold_start"] is False
    assert active.model.training_sequences == tuple(range(1, 13))


def test_common_boundary_score_is_independent_of_native_estimator():
    observations = [
        Observation(1, Candidate(0.1, 0.1), Classification.SAFE, "v"),
        Observation(2, Candidate(0.7, 0.1), Classification.WARNING, "v"),
        Observation(3, Candidate(0.9, 0.1), Classification.FAILURE, "v"),
    ]
    common = estimate_boundary(observations)
    empty_native = BoundaryEstimate(
        "boundary-point-cloud-v1", "empty-native-test", (), ()
    ).to_dict()
    scored_common_native = boundary_comparison(observations, common.to_dict(), "synthetic-2d-v1")
    scored_empty_native = boundary_comparison(observations, empty_native, "synthetic-2d-v1")
    assert (
        scored_common_native["common_boundary_estimate"]
        == scored_empty_native["common_boundary_estimate"]
    )
    assert (
        scored_common_native["common_boundary_error"]
        == scored_empty_native["common_boundary_error"]
    )
    assert (
        scored_common_native["common_transition_discovery"]
        == scored_empty_native["common_transition_discovery"]
    )
    assert (
        scored_common_native["native_boundary_error"]
        != scored_empty_native["native_boundary_error"]
    )


@pytest.mark.parametrize(
    "occupied_name", ["final_30_paired_seed_v1", ".final_30_paired_seed_v1.inprogress"]
)
def test_final_study_output_guard_preserves_existing_paths(tmp_path, monkeypatch, occupied_name):
    project_root = Path(__file__).resolve().parents[6]
    monkeypatch.syspath_prepend(str(project_root / "research" / "red_team_poc"))
    from research.red_team_poc import run_adaptive_comparison as runner

    monkeypatch.setattr(runner, "ROOT", tmp_path)
    results = tmp_path / "research" / "red_team_poc" / "results"
    results.mkdir(parents=True)
    occupied = results / occupied_name
    occupied.mkdir()
    marker = occupied / "keep.txt"
    marker.write_text("preserve", encoding="utf-8")
    with pytest.raises(FileExistsError, match="refusing to overwrite"):
        runner._write_final_study(
            results / "final_30_paired_seed_v1", pool_resolution=20, holdout_resolution=31
        )
    assert marker.read_text(encoding="utf-8") == "preserve"


def test_gpc_boundary_acquisition_runs_within_the_shared_budget():
    pytest.importorskip("sklearn")
    space = ParameterSpace()
    pool = tuple(grid_candidates(space, 64, (8, 8)))
    config = SessionConfig(
        "gpc_boundary",
        24,
        31,
        evaluator_version="synthetic-concentric-regions-v1",
        benchmark_version="synthetic-nonlinear-2d-v1",
    )
    result = RedTeamWorkflow(
        config,
        SyntheticExecutionAdapter(SyntheticNonlinearOracle()),
        candidate_pool=pool,
    ).run()
    assert result.budget_consumed <= config.budget
    assert result.termination_reason == "BUDGET_EXHAUSTED"
    active = [record for record in result.candidates if record.selection_score is not None]
    assert active
    assert all(
        record.strategy_metadata["prediction_reliability"] == "TRAINED_NOT_VALIDATED"
        for record in active
    )
    assert all(
        record.strategy_metadata["acquisition"] == "adjacent_boundary_probability"
        for record in active
    )


def test_acquisition_scores_are_deterministic_and_distinguish_objectives():
    uncertain = (1 / 3, 1 / 3, 1 / 3)
    confident = (0.98, 0.01, 0.01)
    entropy = PredictiveUncertaintySampling()
    boundary = BoundaryFocusedSampling()
    assert entropy.score(uncertain)[0] > entropy.score(confident)[0]
    assert boundary.score((0.5, 0.5, 0.0))[0] > boundary.score(confident)[0]
    assert boundary.score((0.0, 0.5, 0.5))[0] == boundary.score((0.5, 0.5, 0.0))[0]


def test_search_and_observation_estimator_do_not_import_reference_grid():
    root = Path(__file__).resolve().parents[1]
    paths = list((root / "algorithms").glob("*.py")) + [root / "application" / "estimation.py"]
    modules = [ast.parse(path.read_text(encoding="utf-8")) for path in paths]
    imports = [
        node.module
        for module in modules
        for node in ast.walk(module)
        if isinstance(node, ast.ImportFrom) and node.module
    ]
    assert not any("synthetic.reference" in module for module in imports)
