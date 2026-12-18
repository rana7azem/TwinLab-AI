from __future__ import annotations

from collections.abc import Sequence

from app.modules.agents.red_team.algorithms.acquisition import CLASS_ORDER
from app.modules.agents.red_team.domain import (
    Candidate,
    Classification,
    Observation,
    ParameterSpace,
)


class InsufficientTrainingClasses(ValueError):
    pass


class GaussianProcessClassifierModel:
    """Optional scikit-learn GPC wrapper with fixed class ordering and normalized inputs."""

    def __init__(
        self,
        space: ParameterSpace,
        random_state: int,
        *,
        minimum_training_observations: int = 12,
        minimum_observations_per_class: int = 2,
    ):
        if minimum_training_observations < 1 or minimum_observations_per_class < 1:
            raise ValueError("minimum training counts must be positive")
        try:
            import sklearn
            from sklearn.gaussian_process import GaussianProcessClassifier
            from sklearn.gaussian_process.kernels import RBF, ConstantKernel
        except ImportError as exc:
            raise RuntimeError(
                "GPC requires the optional backend extra: pip install -e '.[red-team-ml]'"
            ) from exc

        self.space = space
        self.random_state = random_state
        self.minimum_training_observations = minimum_training_observations
        self.minimum_observations_per_class = minimum_observations_per_class
        self.kernel_description = (
            "ConstantKernel(1.0, (1e-3, 1e3)) * RBF([0.25, 0.25], (0.03, 2.0))"
        )
        kernel = ConstantKernel(1.0, (1e-3, 1e3)) * RBF(
            length_scale=[0.25, 0.25], length_scale_bounds=(0.03, 2.0)
        )
        self._model = GaussianProcessClassifier(
            kernel=kernel,
            optimizer="fmin_l_bfgs_b",
            n_restarts_optimizer=0,
            max_iter_predict=100,
            random_state=random_state,
            multi_class="one_vs_rest",
            n_jobs=1,
        )
        self.version = f"sklearn-gpc-ovr-rbf-v1+sklearn-{sklearn.__version__}"
        self.training_sequences: tuple[int, ...] = ()
        self.observed_classes: tuple[Classification, ...] = ()
        self.class_counts: dict[Classification, int] = {}
        self.prediction_reliability = "UNAVAILABLE"
        self._fitted = False

    def fit(self, observations: Sequence[Observation]) -> None:
        eligible = [
            observation for observation in observations if observation.classification in CLASS_ORDER
        ]
        labels = tuple(
            label
            for label in CLASS_ORDER
            if any(observation.classification == label for observation in eligible)
        )
        if len(labels) < 2:
            raise InsufficientTrainingClasses("GPC needs observations from at least two classes")
        features = [self._normalize(observation.candidate) for observation in eligible]
        targets = [observation.classification.value for observation in eligible]
        self._model.fit(features, targets)
        self.training_sequences = tuple(o.candidate_sequence for o in eligible)
        self.observed_classes = labels
        self.class_counts = {
            label: sum(o.classification == label for o in eligible) for label in CLASS_ORDER
        }
        self.prediction_reliability = (
            "LOW_SAMPLE"
            if len(eligible) < self.minimum_training_observations
            or min(self.class_counts.values()) < self.minimum_observations_per_class
            else "TRAINED_NOT_VALIDATED"
        )
        self._fitted = True

    def predict_proba(self, candidates: Sequence[Candidate]) -> tuple[tuple[float, ...], ...]:
        if not self._fitted:
            raise RuntimeError("fit must be called before predict_proba")
        if not set(CLASS_ORDER).issubset(self.observed_classes):
            missing = [label.value for label in CLASS_ORDER if label not in self.observed_classes]
            raise InsufficientTrainingClasses(
                "probabilities unavailable until each class has observed training data; "
                f"missing: {', '.join(missing)}"
            )
        if not candidates:
            return ()
        raw = self._model.predict_proba([self._normalize(point) for point in candidates])
        model_classes = tuple(self._model.classes_)
        fixed = []
        for row in raw:
            mapped = [0.0] * len(CLASS_ORDER)
            for index, label in enumerate(model_classes):
                mapped[CLASS_ORDER.index(Classification(label))] = float(row[index])
            total = sum(mapped)
            if total <= 0:
                raise RuntimeError("GPC returned a probability vector with no probability mass")
            fixed.append(tuple(value / total for value in mapped))
        return tuple(fixed)

    def _normalize(self, point: Candidate) -> tuple[float, float]:
        errors = self.space.validate(point)
        if errors:
            raise ValueError(
                f"cannot fit or predict outside the configured parameter space: {errors}"
            )
        return (
            (point.x1 - self.space.x1_bounds[0])
            / (self.space.x1_bounds[1] - self.space.x1_bounds[0]),
            (point.x2 - self.space.x2_bounds[0])
            / (self.space.x2_bounds[1] - self.space.x2_bounds[0]),
        )
