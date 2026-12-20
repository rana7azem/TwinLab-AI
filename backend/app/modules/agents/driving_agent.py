from dataclasses import dataclass, field
from math import inf

from pydantic import BaseModel, Field


class AgentDecision(BaseModel):
    action: str
    throttle: float = Field(ge=0.0, le=1.0)
    brake: float = Field(ge=0.0, le=1.0)
    ttc: float | None
    speed_error: float
    reasons: list[str]


@dataclass(slots=True)
class DrivingAgentConfig:
    ttc_threshold: float = 2.0
    kp: float = 0.6
    ki: float = 0.0
    kd: float = 0.05
    max_acceleration: float = 3.0
    max_braking: float = 8.0
    minimum_following_distance: float = 5.0
    follow_time_headway: float = 1.0


@dataclass(slots=True)
class DrivingAgent:
    config: DrivingAgentConfig = field(default_factory=DrivingAgentConfig)
    _integral: float = 0.0
    _previous_error: float = 0.0

    @staticmethod
    def calculate_ttc(ego_speed: float, lead_speed: float, distance: float) -> float | None:
        """Return seconds until contact, or None when the vehicles are not closing."""
        closing_speed = ego_speed - lead_speed
        if distance <= 0:
            return 0.0
        if closing_speed <= 0:
            return None
        return distance / closing_speed

    def decide(
        self,
        ego_speed: float,
        target_speed: float,
        distance_to_lead: float,
        lead_speed: float,
        dt: float = 0.1,
    ) -> AgentDecision:
        speed_error = target_speed - ego_speed
        self._integral += speed_error * dt
        self._integral = max(-10.0, min(10.0, self._integral))
        derivative = (speed_error - self._previous_error) / dt if dt > 0 else 0.0
        self._previous_error = speed_error

        pid_output = (
            self.config.kp * speed_error
            + self.config.ki * self._integral
            + self.config.kd * derivative
        )
        normalized_output = pid_output / self.config.max_acceleration
        ttc = self.calculate_ttc(ego_speed, lead_speed, distance_to_lead)
        reasons: list[str] = []

        if ttc is not None and ttc < self.config.ttc_threshold:
            reasons.append(f"TTC below safety threshold ({ttc:.2f}s)")
            return AgentDecision(
                action="emergency_braking",
                throttle=0.0,
                brake=1.0,
                ttc=ttc,
                speed_error=speed_error,
                reasons=reasons,
            )

        if ttc is None:
            reasons.append("lead vehicle is not closing")
        else:
            reasons.append(f"TTC is {ttc:.2f}s")

        safe_following_distance = max(
            self.config.minimum_following_distance,
            ego_speed * self.config.follow_time_headway,
        )
        if distance_to_lead <= safe_following_distance:
            reasons.append("nearby lead vehicle limits acceleration")
            if ego_speed > lead_speed:
                return AgentDecision(
                    action="brake",
                    throttle=0.0,
                    brake=0.25,
                    ttc=ttc,
                    speed_error=speed_error,
                    reasons=reasons,
                )
            if speed_error > 0:
                return AgentDecision(
                    action="hold_distance",
                    throttle=0.0,
                    brake=0.0,
                    ttc=ttc,
                    speed_error=speed_error,
                    reasons=reasons,
                )

        if abs(speed_error) <= 0.05:
            reasons.append("within speed settling band")
            return AgentDecision(
                action="hold_speed",
                throttle=0.0,
                brake=0.0,
                ttc=ttc,
                speed_error=speed_error,
                reasons=reasons,
            )

        if normalized_output >= 0:
            throttle = min(1.0, max(0.0, normalized_output))
            brake = 0.0
            action = "accelerate" if throttle > 0 else "hold_speed"
        else:
            throttle = 0.0
            brake = min(1.0, max(0.0, -normalized_output))
            action = "brake" if brake > 0 else "hold_speed"
        reasons.append("PID speed tracking")
        return AgentDecision(
            action=action,
            throttle=throttle,
            brake=brake,
            ttc=ttc,
            speed_error=speed_error,
            reasons=reasons,
        )


def finite_ttc(ttc: float | None) -> float:
    return inf if ttc is None else ttc
