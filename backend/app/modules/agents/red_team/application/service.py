from __future__ import annotations

from collections.abc import Callable, Iterable, Sequence
from dataclasses import replace
from uuid import uuid4

from app.modules.agents.red_team.algorithms.acquisition import (
    BoundaryFocusedSampling,
    PredictiveUncertaintySampling,
)
from app.modules.agents.red_team.algorithms.gpc import GaussianProcessSearchStrategy
from app.modules.agents.red_team.algorithms.hybrid import HybridAdaptiveBoundaryRefinement
from app.modules.agents.red_team.algorithms.random_forest import RandomForestSearchStrategy
from app.modules.agents.red_team.algorithms.strategy import (
    GridSearchStrategy,
    IterableSearchStrategy,
    LatinHypercubeSearchStrategy,
    RandomSearchStrategy,
    SearchStrategy,
    SobolSearchStrategy,
)
from app.modules.agents.red_team.application.estimation import estimate_boundary
from app.modules.agents.red_team.domain import (
    Candidate,
    CandidateRecord,
    CandidateStatus,
    LocalExecutionApproval,
    Observation,
    SessionConfig,
    SessionResult,
    SyntheticExecutionRequest,
)
from app.modules.agents.red_team.infrastructure.execution import SyntheticExecutionAdapter

ReviewCallback = Callable[[CandidateRecord], bool | None]


class RedTeamWorkflow:
    """Local synthetic lifecycle coordinator; all evaluation is behind the execution port."""

    def __init__(
        self,
        config: SessionConfig,
        adapter: SyntheticExecutionAdapter,
        review: ReviewCallback | None = None,
        candidates: Iterable[Candidate] | None = None,
        on_transition: Callable[[dict], None] | None = None,
        strategy: SearchStrategy | None = None,
        candidate_pool: Sequence[Candidate] = (),
    ):
        if config.mode == "interactive" and review is None:
            raise ValueError("interactive mode requires a local candidate review callback")
        if config.evaluator_version != adapter.evaluator_version:
            raise ValueError("session evaluator_version must match the synthetic execution adapter")
        if config.benchmark_version != adapter.benchmark_version:
            raise ValueError("session benchmark_version must match the synthetic execution adapter")
        if config.noise_probability != adapter.noise_probability:
            raise ValueError("session noise_probability must match the synthetic execution adapter")
        self.config = config
        self.adapter = adapter
        self.review = review or (lambda _: True)
        self.on_transition = on_transition
        if candidates is not None and strategy is not None:
            raise ValueError("provide candidates or a strategy, not both")
        self.strategy = strategy or self._build_strategy(candidates)
        if self.config.strategy_version is None:
            self.config = replace(self.config, strategy_version=self.strategy.version)
        self._candidate_pool = tuple(candidate_pool)
        self.result = SessionResult(f"synthetic-session-{uuid4()}", self.config)
        self._seen: set[tuple[float, float]] = set()
        self._started = False
        self._cancelled = False
        self._terminal_error: str | None = None

    def _build_strategy(self, candidates: Iterable[Candidate] | None) -> SearchStrategy:
        if candidates is not None:
            return IterableSearchStrategy(candidates)
        if self.config.strategy == "random":
            return RandomSearchStrategy(self.config.space, self.config.seed)
        if self.config.strategy == "grid":
            return GridSearchStrategy(
                self.config.space, self.config.budget, self.config.grid_resolution
            )
        if self.config.strategy == "sobol":
            return SobolSearchStrategy(self.config.space, self.config.budget, self.config.seed)
        if self.config.strategy == "latin_hypercube":
            return LatinHypercubeSearchStrategy(
                self.config.space, self.config.budget, self.config.seed
            )
        if self.config.strategy == "gpc_uncertainty":
            return GaussianProcessSearchStrategy(
                self.config.space, self.config.seed, PredictiveUncertaintySampling()
            )
        if self.config.strategy == "gpc_boundary":
            return GaussianProcessSearchStrategy(
                self.config.space, self.config.seed, BoundaryFocusedSampling()
            )
        if self.config.strategy == "rf_uncertainty":
            return RandomForestSearchStrategy(
                self.config.seed, PredictiveUncertaintySampling()
            )
        if self.config.strategy == "rf_boundary":
            return RandomForestSearchStrategy(
                self.config.seed, BoundaryFocusedSampling()
            )
        if self.config.strategy == "adaptive_boundary_refinement":
            return HybridAdaptiveBoundaryRefinement(
                self.config.space, self.config.seed, self.config.budget
            )
        raise ValueError(f"strategy {self.config.strategy!r} requires an explicit SearchStrategy")

    def cancel(self) -> None:
        self._cancelled = True
        self._event("CANCEL_REQUESTED")

    def _event(self, event: str, **details) -> None:
        transition = {"sequence": len(self.result.transitions) + 1, "event": event, **details}
        self.result.transitions.append(transition)
        if self.on_transition:
            self.on_transition(transition)

    def run(self) -> SessionResult:
        if self._started:
            raise RuntimeError("a session can only be run once")
        self._started = True
        self._event("SESSION_CONFIGURED", mode=self.config.mode, strategy=self.config.strategy)
        self._event("SESSION_STARTED")
        iterator_exhausted = False
        proposal_count = 0
        while (
            self.result.budget_consumed < self.config.budget
            and proposal_count < self.config.proposal_limit
            and not self._cancelled
        ):
            proposal_count += 1
            try:
                available = tuple(
                    point for point in self._candidate_pool if point.key() not in self._seen
                )
                proposal = self.strategy.propose(self.result.observations, available)
            except Exception as exc:
                self._terminal_error = f"{type(exc).__name__}: {exc}"
                self._event("STRATEGY_EXCEPTION", error=self._terminal_error)
                break
            if proposal is None:
                iterator_exhausted = True
                break
            point = proposal.candidate
            sequence = len(self.result.candidates) + 1
            record = CandidateRecord(sequence, point)
            record.selection_score = proposal.score
            record.selection_rationale = proposal.rationale
            record.strategy_metadata = proposal.metadata
            self.result.candidates.append(record)
            self._event(
                "CANDIDATE_PROPOSED",
                candidate_sequence=sequence,
                strategy=self.config.strategy,
                score=proposal.score,
                rationale=proposal.rationale,
                strategy_metadata=proposal.metadata,
            )
            record.validation_errors = self.config.space.validate(point)
            if record.validation_errors:
                record.status = CandidateStatus.INVALID
                self._event(
                    "CANDIDATE_INVALID",
                    candidate_sequence=sequence,
                    errors=record.validation_errors,
                )
                continue
            record.validated = True
            self._event("CANDIDATE_VALIDATED", candidate_sequence=sequence)
            if point.key() in self._seen:
                record.status = CandidateStatus.DUPLICATE
                self._event("CANDIDATE_DUPLICATE", candidate_sequence=sequence)
                continue
            self._seen.add(point.key())
            self._event("LOCAL_REVIEW_REQUIRED", candidate_sequence=sequence)
            reviewed = self.review(record)
            if reviewed is None:
                self._cancelled = True
                self._event("SESSION_CANCELLED_DURING_REVIEW", candidate_sequence=sequence)
                break
            decision = bool(reviewed)
            record.review_decision = "APPROVED" if decision else "REJECTED"
            self.result.review_decisions.append(
                {
                    "candidate_sequence": sequence,
                    "decision": record.review_decision,
                    "scope": "LOCAL_POC_ONLY",
                    "parameter_space_version": self.config.space.version,
                }
            )
            self._event(
                "LOCAL_REVIEW_DECIDED", candidate_sequence=sequence, decision=record.review_decision
            )
            if not decision:
                record.status = CandidateStatus.REJECTED
                continue
            if self.result.budget_consumed >= self.config.budget:
                break
            # Every synthetic execution attempt consumes one budget unit. Invalid,
            # duplicate and rejected proposals consume none; NOT_EVALUABLE and failures do.
            self.result.budget_consumed += 1
            record.budget_consumed = True
            self._event(
                "SYNTHETIC_EXECUTION_STARTED",
                candidate_sequence=sequence,
                budget_consumed=self.result.budget_consumed,
            )
            approval = LocalExecutionApproval(
                session_id=self.result.session_id,
                candidate_sequence=sequence,
                candidate_key=point.key(),
                parameter_space_version=self.config.space.version,
                decision_id=f"local-decision-{uuid4()}",
            )
            self.result.review_decisions[-1]["decision_id"] = approval.decision_id
            request = SyntheticExecutionRequest(
                session_id=self.result.session_id,
                candidate_sequence=sequence,
                candidate=point,
                parameter_space=self.config.space,
                approval=approval,
            )
            try:
                execution = self.adapter.execute(request)
            except Exception as exc:
                self._terminal_error = f"{type(exc).__name__}: {exc}"
                record.execution_status = "FAILED"
                record.execution_error = self._terminal_error
                record.status = CandidateStatus.EXECUTED
                self._event(
                    "SYNTHETIC_EXECUTION_EXCEPTION",
                    candidate_sequence=sequence,
                    error=self._terminal_error,
                    budget_consumed=self.result.budget_consumed,
                )
                break
            record.execution_id = execution.execution_id
            record.execution_status = execution.status
            record.classification = execution.result
            record.status = CandidateStatus.EXECUTED
            self._event(
                "SYNTHETIC_EXECUTION_FINISHED",
                candidate_sequence=sequence,
                execution_id=execution.execution_id,
                status=execution.status,
            )
            if execution.status != "COMPLETED":
                self._event("EXECUTION_FAILURE", candidate_sequence=sequence)
                continue
            assert execution.result is not None
            self.result.observations.append(
                Observation(sequence, point, execution.result, self.config.evaluator_version)
            )
            self._event(
                "OBSERVATION_RECORDED",
                candidate_sequence=sequence,
                classification=execution.result.value,
            )
            self._event("SEARCH_ITERATION_COMPLETED", candidate_sequence=sequence)
        if self._cancelled:
            self.result.termination_reason = "CANCELLED"
        elif self._terminal_error and any(
            event["event"] == "SYNTHETIC_EXECUTION_EXCEPTION" for event in self.result.transitions
        ):
            self.result.termination_reason = "EXECUTION_EXCEPTION"
        elif self._terminal_error:
            self.result.termination_reason = "STRATEGY_EXCEPTION"
        elif self.result.budget_consumed >= self.config.budget:
            self.result.termination_reason = "BUDGET_EXHAUSTED"
        elif iterator_exhausted:
            self.result.termination_reason = "CANDIDATES_EXHAUSTED"
        elif proposal_count >= self.config.proposal_limit:
            self.result.termination_reason = "PROPOSAL_LIMIT_REACHED"
        else:
            self.result.termination_reason = "STOPPED"
        self._event(
            "SESSION_TERMINATED",
            reason=self.result.termination_reason,
            budget_consumed=self.result.budget_consumed,
            error=self._terminal_error,
        )
        self._event("BOUNDARY_ESTIMATION_STARTED", observation_count=len(self.result.observations))
        if hasattr(self.strategy, "estimate_boundary"):
            estimate = self.strategy.estimate_boundary(
                self.result.observations, self._candidate_pool
            )
        else:
            estimate = estimate_boundary(self.result.observations)
        self.result.boundary_estimate = estimate.to_dict()
        self._event(
            "BOUNDARY_ESTIMATE_RECORDED",
            estimator_version=self.result.boundary_estimate["estimator_version"],
        )
        self._event("ENGINEER_REVIEW_READY", provenance="SYNTHETIC")
        return self.result
