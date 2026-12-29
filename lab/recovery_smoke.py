"""Exercise independent recovery replay and the frozen cross-publication study."""

import json

from playwright.sync_api import expect, sync_playwright

with sync_playwright() as pw:
    browser = pw.chromium.launch()
    page = browser.new_page(locale="en-US", viewport={"width": 1400, "height": 960})
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto("http://127.0.0.1:8731/?v=0.16")

    def click(label):
        page.get_by_role("button", name=label, exact=True).click(timeout=5000)

    def widths():
        for w in (390, 768, 1024, 1280, 1400):
            page.set_viewport_size({"width": w, "height": 960})
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"), w

    expect(page.locator(".caseHead")).to_contain_text("payments.api")
    click("Research lab")

    click("Recovery")
    box = page.locator(".recoveryLab")
    expect(box).to_contain_text("5,238")
    widths()
    page.screenshot(path=".hellix/recovery-study.png")
    page.get_by_label("Municipality").select_option("urbana")
    page.get_by_label("Invoice pool").select_option("loss")
    expect(box).to_contain_text("Every unique alternative is wrong")
    page.get_by_label("Independent source behavior").select_option("one_false")
    with page.expect_download() as saved:
        click("Export recovery study")
    assert json.loads(saved.value.path().read_text())["signed"]["adaptive3"]["correct"] == 130
    click("Replay recovery")
    panel = page.locator(".recoveryPanel")
    expect(panel).to_contain_text("2 absent from delivery")

    def check(text):
        click("Verify evidence")
        expect(page.locator(".recoveryResult")).to_contain_text(text)

    check("registry-D, registry-E")
    expect(panel).to_contain_text("2 of 3 reads")
    widths()
    panel.screenshot(path=".hellix/recovery-check.png")
    page.get_by_label("Review threshold").select_option("1")
    check("3 of 3 reads")
    page.get_by_label("Read budget").select_option("1")
    check("insufficient independent evidence")
    page.get_by_label("Read budget").select_option("3")
    page.get_by_label("Review threshold").select_option("0")
    for i, text in enumerate(
        [
            "supported → review",
            "verified clear evidence",
            "independent control conflict",
            "earlier evidence still disputed",
            "verified clear evidence",
            "Recovered authorization · STEP-Y-6-1",
            "unconfirmed",
            "insufficient independent evidence",
        ],
        1,
    ):
        page.get_by_label("Payment or lead").select_option(f"Y-A-Y-{i}-1")
        check(text)
        if i == 6:
            with page.expect_download() as saved:
                click("Save verification")
            assert json.loads(saved.value.path().read_text())["result"]["decision"] == "undecided"
            widths()
    assert not errors, errors
    browser.close()
    print("Passed independent recovery, thresholds, budgets, exports, nine leads and five widths.")
