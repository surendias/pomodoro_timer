#!/usr/bin/env python3
"""Private, PIN-protected web companion for the home-LAN timer."""

import json
import fcntl
import os
import secrets
import socket
import time
from collections import defaultdict, deque
from pathlib import Path

from flask import Flask, jsonify, request, send_from_directory
from waitress import serve

import timer_core


APP_DIR = Path(__file__).resolve().parent
WEB_DIR = APP_DIR / "web"
ACCESS_PATH = Path.home() / ".config" / "pomodoro-timer" / "web-access.json"
app = Flask(__name__)
failed_logins = defaultdict(deque)


def access_config():
    ACCESS_PATH.parent.mkdir(parents=True, exist_ok=True)
    lock_path = ACCESS_PATH.with_suffix(".lock")
    with lock_path.open("a+") as lock:
        fcntl.flock(lock.fileno(), fcntl.LOCK_EX)
        try:
            try:
                return json.loads(ACCESS_PATH.read_text())
            except (OSError, ValueError):
                config = {"pin": f"{secrets.randbelow(100_000_000):08d}", "token": secrets.token_urlsafe(32)}
                temp = ACCESS_PATH.with_suffix(".tmp")
                temp.write_text(json.dumps(config, indent=2) + "\n")
                os.chmod(temp, 0o600)
                os.replace(temp, ACCESS_PATH)
                return config
        finally:
            fcntl.flock(lock.fileno(), fcntl.LOCK_UN)


@app.before_request
def require_pairing():
    if request.path.startswith("/api/") and request.path != "/api/auth":
        config = access_config()
        token = request.headers.get("Authorization", "").removeprefix("Bearer ")
        if not secrets.compare_digest(token, config["token"]):
            return jsonify(error="Pair this device with the PIN shown on your laptop."), 401


@app.get("/")
def index():
    return send_from_directory(WEB_DIR, "index.html")


@app.get("/health")
def health():
    return "ok", 200


@app.post("/api/auth")
def authenticate():
    client = request.remote_addr or "unknown"
    attempts = failed_logins[client]
    now = time.monotonic()
    while attempts and now - attempts[0] > 300:
        attempts.popleft()
    if len(attempts) >= 8:
        return jsonify(error="Too many attempts. Wait a few minutes and try again."), 429

    supplied = str((request.get_json(silent=True) or {}).get("pin", ""))
    config = access_config()
    if secrets.compare_digest(supplied, config["pin"]):
        attempts.clear()
        return jsonify(token=config["token"])
    attempts.append(now)
    return jsonify(error="That PIN did not match. Check the code on your laptop."), 401


@app.get("/api/state")
def get_state():
    return jsonify(timer_core.snapshot())


@app.post("/api/<action>")
def control(action):
    actions = {"start": timer_core.start, "pause": timer_core.pause, "toggle": timer_core.toggle,
               "skip": timer_core.skip, "reset": timer_core.reset}
    if action not in actions:
        return jsonify(error="Unknown timer action"), 404
    actions[action]()
    return jsonify(timer_core.snapshot())


@app.post("/api/settings")
def save_settings():
    try:
        settings = timer_core.update_settings(request.get_json(silent=True) or {})
    except ValueError as error:
        return jsonify(error=str(error)), 400
    state = timer_core.snapshot()
    state["settings"] = settings
    return jsonify(state)


def lan_address():
    probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        probe.connect(("192.0.2.1", 80))
        return probe.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        probe.close()


def main():
    access = access_config()
    host = os.environ.get("POMODORO_HOST", "0.0.0.0")
    port = int(os.environ.get("POMODORO_PORT", "8765"))
    address = "127.0.0.1" if host == "127.0.0.1" else lan_address()
    print(f"Pomodoro phone page: http://{address}:{port}", flush=True)
    print(f"Pairing PIN: {access['pin']}", flush=True)
    print("Keep this laptop awake and on your home Wi-Fi while using the phone page.", flush=True)
    serve(app, host=host, port=port, threads=6)


if __name__ == "__main__":
    main()
