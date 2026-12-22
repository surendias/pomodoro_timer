import pytest

import timer_core


@pytest.fixture
def isolated_timer(tmp_path, monkeypatch):
    config_dir = tmp_path / "config"
    state_dir = tmp_path / "state"
    monkeypatch.setattr(timer_core, "CONFIG_PATH", config_dir / "settings.json")
    monkeypatch.setattr(timer_core, "STATE_DIR", state_dir)
    monkeypatch.setattr(timer_core, "STATE_PATH", state_dir / "timer.json")
    monkeypatch.setattr(timer_core, "LOCK_PATH", state_dir / "timer.lock")
    now = [1_000.0]
    monkeypatch.setattr(timer_core, "_now", lambda: now[0])
    return now


def test_initial_timer_uses_default_work_duration(isolated_timer):
    state = timer_core.snapshot()

    assert state["phase"] == "work"
    assert state["remaining_seconds"] == 25 * 60
    assert state["running"] is False
    assert state["settings"]["auto_start_next_phase"] is True


def test_pause_and_resume_preserve_remaining_time(isolated_timer):
    now = isolated_timer
    timer_core.start()
    now[0] += 20

    assert timer_core.snapshot()["remaining_seconds"] == 25 * 60 - 20

    timer_core.pause()
    paused = timer_core.snapshot()
    now[0] += 90
    assert timer_core.snapshot()["remaining_seconds"] == paused["remaining_seconds"]

    timer_core.start()
    now[0] += 10
    assert timer_core.snapshot()["remaining_seconds"] == paused["remaining_seconds"] - 10


def test_work_completion_advances_and_records_session(isolated_timer):
    now = isolated_timer
    timer_core.update_settings({"work": 1, "short_break": 2, "sessions_per_cycle": 2})
    timer_core.start()
    now[0] += 60

    state = timer_core.snapshot()

    assert state["phase"] == "short_break"
    assert state["remaining_seconds"] == 120
    assert state["completed"] == 1
    assert state["completion_id"] == 1
    assert state["last_completed_phase"] == "work"
    assert state["running"] is True


def test_long_break_follows_configured_session_cadence(isolated_timer):
    now = isolated_timer
    timer_core.update_settings({"work": 1, "sessions_per_cycle": 1})
    timer_core.start()
    now[0] += 60

    state = timer_core.snapshot()
    assert state["phase"] == "long_break"
    assert state["running"] is True


def test_skip_changes_phase_without_counting_a_completed_session(isolated_timer):
    timer_core.skip()
    state = timer_core.snapshot()

    assert state["phase"] == "short_break"
    assert state["completed"] == 0
    assert state["running"] is True


def test_disabling_auto_start_leaves_next_phase_paused(isolated_timer):
    now = isolated_timer
    timer_core.update_settings({"work": 1, "short_break": 2, "auto_start_next_phase": False})
    timer_core.start()
    now[0] += 60

    state = timer_core.snapshot()

    assert state["phase"] == "short_break"
    assert state["remaining_seconds"] == 120
    assert state["running"] is False


@pytest.mark.parametrize("value", [0, -1, 181, "not-a-number"])
def test_invalid_duration_is_rejected_without_changing_settings(isolated_timer, value):
    with pytest.raises(ValueError):
        timer_core.update_settings({"work": value})

    assert timer_core.snapshot()["settings"]["work"] == 25
