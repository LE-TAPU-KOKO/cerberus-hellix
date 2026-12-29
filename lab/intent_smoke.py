"""Exercise transaction evidence replay and the two separate evaluation tracks."""

import json

from playwright.sync_api import expect, sync_playwright

with sync_playwright() as pw:
    browser = pw.chromium.launch()
    page = browser.new_page(locale="en-US", viewport={"width": 1400, "height": 980})
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto("http://127.0.0.1:8731/?v=0.10")

    def click(name):
        page.get_by_role("button", name=name, exact=True).click(timeout=5000)

    def widths():
        for width in (390, 768, 1024, 1280, 1400):
            page.set_viewport_size({"width": width, "height": 980})
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"), width

    expect(page.locator(".caseHead")).to_contain_text("payments.api")
    click("Research lab")
    click("Action intent")
    lab = page.locator(".intentLab")
    expect(lab).to_contain_text("45 / 51")
    expect(lab).to_contain_text("1,191")
    widths()
    page.screenshot(path=".hellix/intent-study.png")
    page.get_by_label("Action environment").select_option("confirmed")
    expect(lab).to_contain_text("5 / 41")
    page.get_by_label("Action population").select_option("all")
    lab.locator("summary").click()
    expect(lab).to_contain_text("simulated changes")
    with page.expect_download() as output:
        click("Export action study")
    assert len(json.loads(output.value.path().read_text())["external"]) == 4
    click("Replay actions")
    detail = page.locator(".intentDetail")
    expect(detail).to_contain_text("confirmed terms differ")
    expect(detail.locator("td[data-alert=true]")).to_have_text("team-9")
    expect(page.locator(".decision .status")).to_have_text("Inconclusive")
    widths()
    detail.screenshot(path=".hellix/intent-detail.png")
    for i, reason in [
        (7, "session invalidated"),
        (6, "confirmation missing"),
        (5, "approval reused"),
        (4, "session limit exceeded"),
        (3, "supported"),
    ]:
        page.get_by_text(f"STEP-T-1-{i}", exact=True).first.click(timeout=4000)
        expect(detail).to_contain_text(reason)
    expect(detail).to_contain_text("Execution receipt · changed")
    page.get_by_title("Hide Audit", exact=True).click(timeout=4000)
    expect(detail).to_contain_text("Execution receipt · missing")
    expect(detail).to_contain_text("supported")
    expect(detail).to_contain_text("440,000")
    click("Reset replay")
    expect(detail).to_contain_text("Execution receipt · changed")
    assert not errors, errors
    browser.close()
    print("Passed intent study, export, signed replays, receipt isolation and five widths.")
