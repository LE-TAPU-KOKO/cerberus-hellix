"""Exercise independent source replay and the frozen cross-publication study."""

import json

from playwright.sync_api import expect, sync_playwright

with sync_playwright() as pw:
    browser = pw.chromium.launch()
    page = browser.new_page(locale="en-US", viewport={"width": 1400, "height": 960})
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto("http://127.0.0.1:8731/?v=0.12")

    def click(label):
        page.get_by_role("button", name=label, exact=True).click(timeout=5000)

    def widths():
        for w in (390, 768, 1024, 1280, 1400):
            page.set_viewport_size({"width": w, "height": 960})
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"), w

    expect(page.locator(".caseHead")).to_contain_text("payments.api")
    click("Research lab")
    click("Legitimacy")
    box = page.locator(".legitimacyLab")
    expect(box).to_contain_text("39 / 39")
    expect(box).to_contain_text("101 / 483")
    page.get_by_label("Legitimacy environment").select_option("collusion")
    expect(box).to_contain_text("7 / 32")
    widths()
    page.screenshot(path=".hellix/legitimacy-study.png")
    page.get_by_label("Legitimacy population").select_option("all")
    expect(box).to_contain_text("14 / 57")
    page.get_by_label("External legitimacy task").select_option("communication")
    expect(box).to_contain_text("200 / 657")
    expect(box).to_contain_text("9 / 545")
    expect(box).to_contain_text("543 / 545")
    widths()
    box.locator("summary").click()
    expect(box).to_contain_text("Repeat recall")
    with page.expect_download() as saved:
        click("Export legitimacy study")
    assert len(json.loads(saved.value.path().read_text())["signed"]) == 4
    click("Replay purchases")
    detail = page.locator(".legitimacyDetail")
    expect(detail).to_contain_text("known contact denied payment")
    expect(detail).to_contain_text("urgency")
    expect(page.locator(".businessDetail:not(.legitimacyDetail)")).to_contain_text(
        "evidence aligned"
    )
    expect(page.locator(".decision .status")).to_have_text("Inconclusive")
    widths()
    page.locator(".intentDetail").screenshot(path=".hellix/legitimacy-detail.png")
    page.get_by_title("Hide Audit", exact=True).click(timeout=5000)
    expect(page.locator(".intentDetail")).to_contain_text("receipt · missing")
    expect(detail).to_contain_text("known contact denied payment")
    click("Reset replay")
    for i, status in [
        (2, "independent evidence agrees"),
        (3, "scope mismatch"),
        (4, "suspended"),
        (5, "shared evidence"),
        (6, "communication needs review"),
        (7, "cancelled"),
        (8, "callback missing"),
    ]:
        page.get_by_text(f"STEP-L-1-{i}", exact=True).first.click(timeout=5000)
        expect(detail).to_contain_text(status)
    assert not errors, errors
    browser.close()
    print("Passed legitimacy study, evidence checks, export, removal and five widths.")
