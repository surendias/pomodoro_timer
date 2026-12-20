import json
import os
import socket
import subprocess
import sys
import time
from pathlib import Path
from urllib.error import URLError
from urllib.request import urlopen

import pytest


PROJECT_DIR = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="session")
def isolated_phone_server(tmp_path_factory):
    home = tmp_path_factory.mktemp("pomodoro-home")
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]

    env = os.environ.copy()
    env.update({"HOME": str(home), "POMODORO_HOST": "127.0.0.1", "POMODORO_PORT": str(port)})
    process = subprocess.Popen(
        [sys.executable, str(PROJECT_DIR / "web_server.py")],
        cwd=PROJECT_DIR,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    url = f"http://127.0.0.1:{port}"
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline:
        if process.poll() is not None:
            output = process.communicate()[0]
            pytest.fail(f"Isolated phone server exited early:\n{output}")
        try:
            with urlopen(f"{url}/health", timeout=0.5) as response:
                if response.status == 200:
                    break
        except (OSError, URLError):
            time.sleep(0.1)
    else:
        process.terminate()
        output = process.communicate(timeout=5)[0]
        pytest.fail(f"Isolated phone server did not become healthy:\n{output}")

    access_path = home / ".config" / "pomodoro-timer" / "web-access.json"
    yield {"url": url, "pin": json.loads(access_path.read_text())["pin"], "home": home}

    process.terminate()
    try:
        process.wait(timeout=5)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait(timeout=5)


@pytest.fixture(scope="session")
def chrome_browser():
    from playwright.sync_api import sync_playwright

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="chrome", headless=True)
        yield browser
        browser.close()
