from __future__ import annotations

from collections import Counter

import pytest

from app.modules.agents.red_team.algorithms.strategy import (
    LatinHypercubeSearchStrategy,
    SobolSearchStrategy,
)
from app.modules.agents.red_team.application.reporting import write_csv, write_json, write_svg
from app.modules.agents.red_team.application.service import RedTeamWorkflow
from app.modules.agents.red_team.domain import (
    Classification,
    Observation,
    ParameterSpace,
    SessionConfig,
)
from app.modules.agents.red_team.infrastructure.execution import SyntheticExecutionAdapter
from app.modules.agents.red_team.infrastructure.synthetic.oracle import SyntheticOracle


@pytest.mark.parametrize(
    ("strategy_type", "name"),
    [
        (SobolSearchStrategy, "sobol"),
        (LatinHypercubeSearchStrategy, "latin_hypercube"),
    ],
)
@pytest.mark.parametrize("budget", [20, 40, 60])
def test_space_filling_designs_are_bounded_unique_and_reproducible(
    strategy_type, name: str, budget: int
) -> None:
    space = ParameterSpace((2.0, 5.0), (-4.0, 3.0))
    first = strategy_type(space, budget, 202801)
    second = strategy_type(space, budget, 202801)
    different_seed = strategy_type(space, budget, 202802)

    proposals = [first.propose(()) for _ in range(budget)]
    repeated = [second.propose(()) for _ in range(budget)]
    other = [different_seed.propose(()) for _ in range(budget)]
    assert all(proposal is not None for proposal in proposals)
    points = [proposal.candidate for proposal in proposals]
    assert points == [proposal.candidate for proposal in repeated]
    assert points != [proposal.candidate for proposal in other]
    assert len({point.key() for point in points}) == budget
    assert all(not space.validate(point) for point in points)
    assert first.propose(()) is None
    assert proposals[0].metadata["candidate_sequence_index"] == 1
    assert proposals[-1].metadata["candidate_sequence_index"] == budget
    assert proposals[0].metadata["seed"] == 202801
    assert proposals[0].metadata["sampling_method"]
    assert name in {"sobol", "latin_hypercube"}


@pytest.mark.parametrize("budget,generated", [(20, 32), (40, 64), (60, 64)])
def test_sobol_prefix_is_reproducible_across_requested_budgets(budget: int, generated: int) -> None:
    short = SobolSearchStrategy(ParameterSpace(), 20, 202801)
    longer = SobolSearchStrategy(ParameterSpace(), budget, 202801)
    short_points = [short.propose(()).candidate for _ in range(20)]
    long_points = [longer.propose(()).candidate for _ in range(budget)]

    assert longer.generated_sequence_size == generated
    assert short_points == long_points[:20]
    assert longer.propose(()) is None


@pytest.mark.parametrize("budget", [20, 40, 60])
def test_latin_hypercube_has_one_point_per_stratum_in_each_dimension(budget: int) -> None:
    strategy = LatinHypercubeSearchStrategy(ParameterSpace(), budget, 202801)
    points = [strategy.propose(()).candidate for _ in range(budget)]

    for coordinate in ("x1", "x2"):
        strata = Counter(
            min(budget - 1, int(getattr(point, coordinate) * budget)) for point in points
        )
        assert strata == Counter({index: 1 for index in range(budget)})


@pytest.mark.parametrize(
    ("strategy_type", "strategy_name"),
    [
        (SobolSearchStrategy, "sobol"),
        (LatinHypercubeSearchStrategy, "latin_hypercube"),
    ],
)
def test_strategy_proposals_ignore_observed_labels(strategy_type, strategy_name: str) -> None:
    space = ParameterSpace()
    first = strategy_type(space, 4, 17)
    second = strategy_type(space, 4, 17)
    point = first.propose(()).candidate
    alternate_labels = [
        Observation(1, point, Classification.NOT_EVALUABLE, "synthetic-regions-v1")
    ]

    second.propose(())
    assert first.propose(alternate_labels).candidate == second.propose(()).candidate
    assert SessionConfig(strategy_name, 4, 17).strategy == strategy_name


@pytest.mark.parametrize("strategy_name", ["sobol", "latin_hypercube"])
def test_space_filling_workflow_consumes_budget_and_exports_existing_artifacts(
    strategy_name: str, tmp_path
) -> None:
    budget = 6
    result = RedTeamWorkflow(
        SessionConfig(strategy_name, budget, 23),
        SyntheticExecutionAdapter(SyntheticOracle(seed=23)),
    ).run()

    assert result.budget_consumed == budget
    consumed = [candidate for candidate in result.candidates if candidate.budget_consumed]
    assert len(consumed) == budget
    assert result.config.strategy_version
    assert all(candidate.strategy_metadata for candidate in result.candidates)
    assert result.boundary_estimate is not None

    write_json(result, tmp_path / "trial-workflow.json")
    write_csv(result, tmp_path / "trial.csv")
    write_svg(result, tmp_path / "trial.svg")
    assert (tmp_path / "trial-workflow.json").is_file()
    assert (tmp_path / "trial.csv").is_file()
    assert (tmp_path / "trial.svg").is_file()


@pytest.mark.parametrize("strategy_name", ["sobol", "latin_hypercube"])
def test_non_evaluable_observation_consumes_attempt_without_changing_sequence(
    strategy_name: str,
) -> None:
    result = RedTeamWorkflow(
        SessionConfig(strategy_name, 3, 41),
        SyntheticExecutionAdapter(SyntheticOracle(seed=41), not_evaluable_sequences={2}),
    ).run()
    assert result.budget_consumed == 3
    evaluable = [
        item
        for item in result.observations
        if item.classification != Classification.NOT_EVALUABLE
    ]
    assert len(evaluable) == 2
    assert result.candidates[1].classification == Classification.NOT_EVALUABLE
    assert [item.sequence for item in result.candidates] == [1, 2, 3]
