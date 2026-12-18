from chronos_replay import ReplayEngine, RunStore
from chronos_replay.demo import seed_demo_run


def test_fork_patches_selected_step_and_replays_downstream(tmp_path):
    db_path = tmp_path / "replay.db"
    run_id = seed_demo_run(db_path)
    engine = ReplayEngine(RunStore(db_path))

    result = engine.fork_and_replay(
        run_id,
        step_index=2,
        patched_output={"source_status": "fresh", "value": 0.88},
    )

    assert result.base_run_id == run_id
    assert result.forked_from_step == 2
    assert result.diffs[2].changed is True
    assert result.diffs[2].after == {"source_status": "fresh", "value": 0.88}
    assert result.diffs[3].after["stale_cache"] is False
    assert "fresh" in result.diffs[3].after["summary"]


def test_fork_rejects_missing_run_and_out_of_range_step(tmp_path):
    engine = ReplayEngine(RunStore(tmp_path / "invalid.db"))

    try:
        engine.fork_and_replay("missing", 0, {})
    except KeyError:
        pass
    else:
        raise AssertionError("Expected missing run to raise KeyError")

    run_id = seed_demo_run(tmp_path / "invalid.db")
    try:
        engine.fork_and_replay(run_id, 99, {})
    except IndexError:
        pass
    else:
        raise AssertionError("Expected invalid step to raise IndexError")
