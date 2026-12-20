from app.modules.simulation.longitudinal import SimulationResult


class EvaluationMetrics:
    """Small evaluation view; it intentionally makes no safety guarantee."""

    def __init__(self, result: SimulationResult) -> None:
        self.collision = result.collision
        self.minimum_ttc = result.minimum_ttc
        self.initial_ego_speed = result.initial_ego_speed
        self.final_ego_speed = result.final_ego_speed
        self.maximum_braking = result.maximum_braking
        self.steps = result.steps


def evaluate(result: SimulationResult) -> EvaluationMetrics:
    return EvaluationMetrics(result)
