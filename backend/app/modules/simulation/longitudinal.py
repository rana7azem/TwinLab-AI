from dataclasses import dataclass
from enum import StrEnum

from app.modules.agents.driving_agent import AgentDecision, DrivingAgent


class ScenarioName(StrEnum):
    NORMAL_DRIVING = "normal_driving"
    SLOWER_LEAD = "slower_lead"
    EMERGENCY_BRAKING = "emergency_braking"


SCENARIOS = tuple(item.value for item in ScenarioName)


@dataclass(frozen=True, slots=True)
class ScenarioConfig:
    lead_start: float
    ego_speed: float
    lead_speed: float
    target_speed: float
    duration: float = 10.0


SCENARIO_CONFIGS = {
    ScenarioName.NORMAL_DRIVING: ScenarioConfig(35.0, 10.0, 12.0, 12.0),
    ScenarioName.SLOWER_LEAD: ScenarioConfig(30.0, 12.0, 8.0, 12.0),
    ScenarioName.EMERGENCY_BRAKING: ScenarioConfig(25.0, 12.0, 12.0, 12.0),
}


@dataclass(frozen=True, slots=True)
class TelemetrySample:
    time: float
    ego_speed: float
    lead_speed: float
    distance_to_lead: float
    ttc: float | None
    throttle: float
    brake: float


@dataclass(frozen=True, slots=True)
class SimulationResult:
    scenario: str
    duration: float
    collision: bool
    minimum_ttc: float | None
    initial_ego_speed: float
    final_ego_speed: float
    maximum_braking: float
    steps: int
    decisions: tuple[AgentDecision, ...]
    telemetry: tuple[TelemetrySample, ...]


def _lead_acceleration(scenario: ScenarioName, time: float, lead_speed: float) -> float:
    if scenario is ScenarioName.EMERGENCY_BRAKING and 2.0 <= time < 3.0:
        return -10.0
    return 0.0 if lead_speed > 0 else 0.0


def detect_collision(distance_to_lead: float) -> bool:
    return distance_to_lead <= 0.0


def run_simulation(
    scenario: ScenarioName | str,
    *,
    dt: float = 0.1,
    max_duration: float = 10.0,
) -> SimulationResult:
    scenario_name = ScenarioName(scenario)
    config = SCENARIO_CONFIGS[scenario_name]
    agent = DrivingAgent()
    ego_position, lead_position = 0.0, config.lead_start
    ego_speed, lead_speed = config.ego_speed, config.lead_speed
    decisions: list[AgentDecision] = []
    telemetry: list[TelemetrySample] = []
    minimum_ttc = float("inf")
    maximum_braking = 0.0
    collision = False
    steps = 0
    duration = min(config.duration, max_duration)

    while steps * dt < duration:
        time = round(steps * dt, 10)
        distance = lead_position - ego_position
        decision = agent.decide(ego_speed, config.target_speed, distance, lead_speed, dt)
        decisions.append(decision)
        if decision.ttc is not None:
            minimum_ttc = min(minimum_ttc, decision.ttc)
        maximum_braking = max(maximum_braking, decision.brake)
        telemetry.append(
            TelemetrySample(
                time=time,
                ego_speed=ego_speed,
                lead_speed=lead_speed,
                distance_to_lead=distance,
                ttc=decision.ttc,
                throttle=decision.throttle,
                brake=decision.brake,
            )
        )

        ego_acceleration = decision.throttle * 3.0 - decision.brake * 8.0
        lead_acceleration = _lead_acceleration(scenario_name, time, lead_speed)
        ego_speed = max(0.0, ego_speed + ego_acceleration * dt)
        lead_speed = max(0.0, lead_speed + lead_acceleration * dt)
        ego_position += ego_speed * dt
        lead_position += lead_speed * dt
        steps += 1
        if detect_collision(lead_position - ego_position):
            collision = True
            break

    return SimulationResult(
        scenario=scenario_name.value,
        duration=round(steps * dt, 10),
        collision=collision,
        minimum_ttc=None if minimum_ttc == float("inf") else minimum_ttc,
        initial_ego_speed=config.ego_speed,
        final_ego_speed=ego_speed,
        maximum_braking=maximum_braking,
        steps=steps,
        decisions=tuple(decisions),
        telemetry=tuple(telemetry),
    )
