from app.modules.agents.driving_agent import DrivingAgent, DrivingAgentConfig


def test_ttc_with_closing_vehicle() -> None:
    assert DrivingAgent.calculate_ttc(10.0, 5.0, 25.0) == 5.0


def test_ttc_with_no_closing_vehicle() -> None:
    assert DrivingAgent.calculate_ttc(5.0, 10.0, 25.0) is None


def test_emergency_braking_decision() -> None:
    agent = DrivingAgent(DrivingAgentConfig(ttc_threshold=2.0))
    decision = agent.decide(10.0, 12.0, 3.0, 8.0)

    assert decision.action == "emergency_braking"
    assert decision.throttle == 0.0
    assert decision.brake == 1.0


def test_emergency_braking_has_priority_over_pid() -> None:
    agent = DrivingAgent(DrivingAgentConfig(kp=100.0, ki=100.0, kd=100.0))
    decision = agent.decide(10.0, 100.0, 3.0, 8.0)

    assert decision.action == "emergency_braking"
    assert decision.throttle == 0.0
    assert decision.brake == 1.0


def test_close_following_does_not_accelerate_when_ttc_is_not_finite() -> None:
    agent = DrivingAgent()
    decision = agent.decide(0.0, 12.0, 0.5, 0.0)

    assert decision.ttc is None
    assert decision.action == "hold_distance"
    assert decision.throttle == 0.0
    assert decision.brake == 0.0


def test_outputs_are_clamped() -> None:
    agent = DrivingAgent(DrivingAgentConfig(kp=100.0, ki=0.0, kd=0.0))
    assert agent.decide(0.0, 100.0, 100.0, 100.0).throttle == 1.0

    agent = DrivingAgent(DrivingAgentConfig(kp=100.0, ki=0.0, kd=0.0))
    assert agent.decide(100.0, 0.0, 100.0, 100.0).brake == 1.0
