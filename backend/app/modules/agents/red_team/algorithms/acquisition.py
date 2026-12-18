from __future__ import annotations

from collections.abc import Sequence
from math import log
from typing import Protocol

from app.modules.agents.red_team.domain import Classification

CLASS_ORDER = (Classification.SAFE, Classification.WARNING, Classification.FAILURE)


class AcquisitionStrategy(Protocol):
    name: str

    def score(self, probabilities: Sequence[float]) -> tuple[float, str]: ...


class PredictiveUncertaintySampling:
    name = "predictive_entropy"

    def score(self, probabilities: Sequence[float]) -> tuple[float, str]:
        entropy = -sum(p * log(p) for p in probabilities if p > 0.0)
        return entropy, "Maximum predictive class entropy"


class BoundaryFocusedSampling:
    name = "adjacent_boundary_probability"

    def score(self, probabilities: Sequence[float]) -> tuple[float, str]:
        safe, warning, failure = probabilities
        safe_warning = safe * warning
        warning_failure = warning * failure
        score = safe_warning + warning_failure
        if safe_warning >= warning_failure:
            rationale = "Adjacent SAFE/WARNING probability mass"
        else:
            rationale = "Adjacent WARNING/FAILURE probability mass"
        return score, rationale
