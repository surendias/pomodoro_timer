"""Shared timer state used by the GTK app and the phone web interface."""

import fcntl
import json
import math
import os
import time
from contextlib import contextmanager
from pathlib import Path


CONFIG_PATH = Path.home() / ".config" / "pomodoro-timer" / "settings.json"
STATE_DIR = Path.home() / ".local" / "state" / "pomodoro-timer"
STATE_PATH = STATE_DIR / "timer.json"
LOCK_PATH = STATE_DIR / "timer.lock"
DEFAULTS = {
    "work": 25,
    "short_break": 5,
    "long_break": 15,
    "sessions_per_cycle": 4,
    "auto_start_next_phase": True,
}
PHASES = {"work", "short_break", "long_break"}


def _read_settings():
    try:
        data = json.loads(CONFIG_PATH.read_text())
        settings = DEFAULTS.copy()
        for key, value in data.items():
            if key not in DEFAULTS:
                continue
            if key == "auto_start_next_phase":
                if isinstance(value, bool):
                    settings[key] = value
            else:
                settings[key] = int(value)
        return settings
    except (OSError, ValueError, TypeError):
        return DEFAULTS.copy()


def _phase_seconds(phase, settings):
    return settings[phase] * 60


def _now():
    return time.time()


def _new_state(settings):
    return {
        "phase": "work",
        "completed": 0,
        "running": False,
        "remaining": _phase_seconds("work", settings),
        "deadline": None,
        "completion_id": 0,
        "last_completed_phase": None,
    }


def _read_state(settings):
    try:
        data = json.loads(STATE_PATH.read_text())
        state = {**_new_state(settings), **data}
        if state["phase"] not in PHASES:
            return _new_state(settings)
        return state
    except (OSError, ValueError, TypeError):
        return _new_state(settings)


def _write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(json.dumps(data, indent=2) + "\n")
    os.chmod(temp, 0o600)
    os.replace(temp, path)


@contextmanager
def _locked_state(write=True):
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    with LOCK_PATH.open("a+") as lock:
        fcntl.flock(lock.fileno(), fcntl.LOCK_EX)
        settings = _read_settings()
        state = _read_state(settings)
        try:
            yield state, settings
        finally:
            if write:
                _write_json(STATE_PATH, state)
            fcntl.flock(lock.fileno(), fcntl.LOCK_UN)


def _remaining(state):
    if state["running"] and state["deadline"] is not None:
        return max(0.0, float(state["deadline"]) - _now())
    return max(0.0, float(state["remaining"]))


def _next_phase(state, settings):
    if state["phase"] == "work":
        cadence = settings["sessions_per_cycle"]
        state["phase"] = "long_break" if state["completed"] and state["completed"] % cadence == 0 else "short_break"
    else:
        state["phase"] = "work"
    state["remaining"] = _phase_seconds(state["phase"], settings)
    state["running"] = settings["auto_start_next_phase"]
    state["deadline"] = _now() + state["remaining"] if state["running"] else None


def _finish_if_due(state, settings):
    if state["running"] and state["deadline"] is not None and _now() >= state["deadline"]:
        finished = state["phase"]
        if finished == "work":
            state["completed"] += 1
        state["completion_id"] += 1
        state["last_completed_phase"] = finished
        _next_phase(state, settings)
        return True
    return False


def snapshot():
    with _locked_state(write=False) as (state, settings):
        if _finish_if_due(state, settings):
            _write_json(STATE_PATH, state)
        remaining = _remaining(state)
        total = _phase_seconds(state["phase"], settings)
        return {
            "phase": state["phase"],
            "phase_name": {"work": "Focus time", "short_break": "Short break", "long_break": "Long break"}[state["phase"]],
            "running": state["running"],
            "remaining_seconds": math.ceil(remaining),
            "total_seconds": total,
            "progress": min(1.0, max(0.0, 1 - remaining / total if total else 0.0)),
            "completed": int(state["completed"]),
            "sessions_per_cycle": settings["sessions_per_cycle"],
            "completion_id": int(state["completion_id"]),
            "last_completed_phase": state["last_completed_phase"],
            "settings": settings,
        }


def start():
    with _locked_state() as (state, _settings):
        _finish_if_due(state, _settings)
        if not state["running"]:
            state["deadline"] = _now() + _remaining(state)
            state["running"] = True


def pause():
    with _locked_state() as (state, settings):
        _finish_if_due(state, settings)
        if state["running"]:
            state["remaining"] = _remaining(state)
            state["running"] = False
            state["deadline"] = None


def toggle():
    state = snapshot()
    pause() if state["running"] else start()


def skip():
    with _locked_state() as (state, settings):
        _finish_if_due(state, settings)
        _next_phase(state, settings)


def reset():
    with _locked_state() as (state, settings):
        state["running"] = False
        state["deadline"] = None
        state["remaining"] = _phase_seconds(state["phase"], settings)


def update_settings(values):
    if not isinstance(values, dict):
        raise ValueError("Settings must be an object")
    settings = _read_settings()
    for key in DEFAULTS:
        if key in values:
            if key == "auto_start_next_phase":
                if not isinstance(values[key], bool):
                    raise ValueError("auto_start_next_phase must be true or false")
                settings[key] = values[key]
                continue
            try:
                value = int(values[key])
            except (ValueError, TypeError):
                raise ValueError(f"{key} must be a whole number") from None
            maximum = 12 if key == "sessions_per_cycle" else 180
            if not 1 <= value <= maximum:
                raise ValueError(f"{key} must be between 1 and {maximum}")
            settings[key] = value
    with _locked_state() as (state, _current_settings):
        _write_json(CONFIG_PATH, settings)
        if not state["running"]:
            state["remaining"] = _phase_seconds(state["phase"], settings)
    return settings
