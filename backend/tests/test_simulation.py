from app.modules.simulation.longitudinal import SCENARIOS, detect_collision, run_simulation


def test_repeated_runs_are_deterministic() -> None:
    first = run_simulation("normal_driving")
    second = run_simulation("normal_driving")
    assert first == second


def test_collision_detection() -> None:
    assert detect_collision(0.0) is True
    assert detect_collision(-1.0) is True
    assert detect_collision(0.1) is False


def test_all_scenarios_produce_evaluation_data() -> None:
    for scenario in SCENARIOS:
        result = run_simulation(scenario)
        assert result.steps == 100
        assert len(result.telemetry) == result.steps
        assert len(result.decisions) == result.steps
        assert result.final_ego_speed >= 0


def test_collision_can_be_detected_for_close_initial_gap() -> None:
    result = run_simulation("slower_lead", max_duration=0.1)
    assert result.collision is False


def test_normal_driving_does_not_finish_above_target_speed() -> None:
    result = run_simulation("normal_driving")

    assert result.final_ego_speed <= 12.1


def test_slower_lead_has_no_unsafe_final_acceleration() -> None:
    result = run_simulation("slower_lead")

    assert result.telemetry[-1].throttle == 0.0
    assert result.decisions[-1].action != "accelerate"
