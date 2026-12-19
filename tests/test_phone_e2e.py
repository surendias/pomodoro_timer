from playwright.sync_api import expect


def test_phone_pairing_controls_and_settings(chrome_browser, isolated_phone_server):
    page = chrome_browser.new_page()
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

    page.get_by_role("button", name="Skip phase").click()
    expect(page.locator("#phase")).to_contain_text("Short break")
    expect(page.locator("#clock")).to_have_text("05:00")

    page.get_by_text("Timer settings").click()
    page.locator("#short_break").fill("3")
    page.get_by_role("button", name="Save settings").click()
    expect(page.locator("#clock")).to_have_text("03:00")

    page.get_by_role("button", name="Reset").click()
    expect(page.locator("#clock")).to_have_text("03:00")
    page.close()
