from src import speed, traces


def test_trajectory_reaches_its_target_without_overshooting():
    for target in (2_000, 10_000):
        state = speed.trajectory(target, f"t-{target}")
        assert target - 400 <= traces.approx_tokens(state) <= target + 1_500


def test_trajectories_differ_by_seed_and_repeat_by_seed():
    assert speed.trajectory(2_000, "a") == speed.trajectory(2_000, "a")
    assert speed.trajectory(2_000, "a")[1] != speed.trajectory(2_000, "b")[1]


def test_tool_results_answer_their_calls():
    state = speed.trajectory(3_000, "calls")
    calls = [m["tool_calls"][0]["id"] for m in state if m.get("tool_calls")]
    results = [m["tool_call_id"] for m in state if m["role"] == "tool"]
    assert calls == results
