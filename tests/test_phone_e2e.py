import fcntl
import json
import os
import time
from pathlib import Path

from playwright.sync_api import expect


def test_phone_pairing_controls_and_settings(chrome_browser, isolated_phone_server):
    page = chrome_browser.new_page()
    page.add_init_script("""
      window.__toneCount = 0;
      class FakeParam { setValueAtTime() {} exponentialRampToValueAtTime() {} }
      class FakeAudioNode {
        constructor() { this.frequency = new FakeParam(); this.gain = new FakeParam(); }
        connect() {} start() {} stop() {}
      }
      class FakeAudioContext {
        constructor() { this.state = "running"; this.currentTime = 0; this.destination = {}; }
        createOscillator() { window.__toneCount++; return new FakeAudioNode(); }
        createGain() { return new FakeAudioNode(); }
        resume() { return Promise.resolve(); }
      }
      window.AudioContext = FakeAudioContext;
    """)
    page.goto(isolated_phone_server["url"])

    expect(page.get_by_role("heading", name="Pomodoro")).to_be_visible()
    expect(page.locator("#pairing")).to_be_visible()
    expect(page.locator("#connection")).to_have_text("Connecting…")
    unauthenticated_state = page.request.get(f"{isolated_phone_server['url']}/api/state")
    assert unauthenticated_state.status == 401

    page.locator("#pin").fill(isolated_phone_server["pin"])
    page.get_by_role("button", name="Connect this phone").click()

    expect(page.locator("#pairing")).to_be_hidden()
    expect(page.locator("#connection")).to_have_text("● Connected")
    expect(page.locator("#phase")).to_contain_text("Focus time")
    expect(page.locator("#clock")).to_have_text("25:00")

    page.get_by_role("button", name="Start").click()
    expect(page.get_by_role("button", name="Pause")).to_be_visible()
    expect(page.locator("#clock")).not_to_have_text("25:00", timeout=3000)
    page.get_by_role("button", name="Pause").click()
    expect(page.get_by_role("button", name="Resume")).to_be_visible()

    page.get_by_text("Timer settings").click()
    auto_start = page.locator("#auto_start_next_phase")
    expect(auto_start).to_be_checked()
    auto_start.uncheck()
    page.get_by_role("button", name="Save settings").click()

    page.get_by_role("button", name="Skip phase").click()
    expect(page.locator("#phase")).to_contain_text("Short break")
    expect(page.locator("#clock")).to_have_text("05:00")

    page.locator("#short_break").fill("3")
    page.get_by_role("button", name="Save settings").click()
    expect(page.locator("#clock")).to_have_text("03:00")

    page.get_by_role("button", name="Reset").click()
    expect(page.locator("#clock")).to_have_text("03:00")
    auto_start.check()
    page.get_by_role("button", name="Save settings").click()

    state_path = Path(isolated_phone_server["home"]) / ".local/state/pomodoro-timer/timer.json"
    lock_path = state_path.parent / "timer.lock"
    with lock_path.open("a+") as lock:
        fcntl.flock(lock.fileno(), fcntl.LOCK_EX)
        state = json.loads(state_path.read_text())
        state["running"] = True
        state["deadline"] = time.time() - 1
        temporary_path = state_path.with_suffix(".test-tmp")
        temporary_path.write_text(json.dumps(state))
        os.replace(temporary_path, state_path)
        fcntl.flock(lock.fileno(), fcntl.LOCK_UN)

    expect(page.locator("#completion-popup")).to_be_visible(timeout=4000)
    expect(page.locator("#completion-message")).to_have_text("Short break finished")
    assert page.locator("#completion-popup").evaluate("element => getComputedStyle(element).position") == "fixed"
    expect(page.locator("#phase")).to_contain_text("Focus time")
    expect(page.get_by_role("button", name="Pause")).to_be_visible()
    page.wait_for_function("window.__toneCount === 2", timeout=3000)
    page.close()
