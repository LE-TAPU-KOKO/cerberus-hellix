"""Exercise decision recovery replay and the frozen cross-publication study."""

import json

from playwright.sync_api import expect, sync_playwright

with sync_playwright() as pw:
    browser = pw.chromium.launch()
    page = browser.new_page(locale="en-US", viewport={"width": 1400, "height": 960})
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto("http://127.0.0.1:8731/?v=0.18")

    def click(label):
        page.get_by_role("button", name=label, exact=True).click(timeout=5000)

    def widths():
        for w in (390, 768, 1024, 1280, 1400):
            page.set_viewport_size({"width": w, "height": 960})
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"), w

    expect(page.locator(".caseHead")).to_contain_text("payments.api")
    click("Research lab")

    click("Decision recovery")
    lab = page.locator(".resolutionLab")
    expect(lab).to_contain_text("120 cases")
    widths()
    page.screenshot(path=".hellix/resolution-study.png")
    page.get_by_label("Reserve behavior").select_option("both_reversed")
    expect(lab).to_contain_text("16 cases")
    page.get_by_label("Original panel").select_option("switch")
    page.get_by_label("Message collection").select_option("TREC_07")
    expect(lab).to_contain_text("5,591")
    page.get_by_label("Message collection").select_option("YouTube")
    expect(lab).to_contain_text("653 held-out messages")
    expect(lab).to_contain_text("No qualifying threshold")
    page.get_by_label("Primary intervention").select_option("reversal")
    page.get_by_label("Reserve reversal").select_option("2")
    widths()
    with page.expect_download() as saved:
        click("Export recovery results")
    data = json.loads(saved.value.path().read_text())
    assert data["signed"]["scenarios"]["two"]["guard_reserve"]["correct"] == 120
    assert data["external"]["targets"]["YouTube"]["n"] == 653
    click("Replay decision recovery")
    panel = page.locator(".recoveryPanel")
    click("Verify evidence")
    expect(panel).to_contain_text("matching reserve evidence")
    expect(panel).to_contain_text("512 calibration cases")
    expect(panel).to_contain_text("2 of 3 reads")
    widths()
    panel.screenshot(path=".hellix/resolution-panel.png")
    page.get_by_label("Decision policy").select_option("balanced")
    click("Verify evidence")
    expect(panel).to_contain_text("defer at lower modeled cost")
    page.get_by_label("Decision policy").select_option("recheck")
    click("Verify evidence")
    expect(panel).to_contain_text("review · matching reserve evidence")
    expect(panel).to_contain_text("3 of 3 reads")
    widths()
    page.get_by_label("Decision policy").select_option("reserve")
    page.get_by_label("Read budget").select_option("1")
    click("Verify evidence")
    expect(panel).to_contain_text("two reserve reads required")
    page.get_by_label("Read budget").select_option("2")
    page.get_by_label("Payment or lead").select_option("Y-A-Y-2-1")
    click("Verify evidence")
    expect(panel).to_contain_text("supported · matching reserve evidence")
    with page.expect_download() as saved:
        click("Save verification")
    proof = json.loads(saved.value.path().read_text())["result"]
    assert proof["resolution"]["score"] == 90 and proof["reads"] == 2
    page.get_by_label("Payment or lead").select_option("Y-A-Y-8-1")
    click("Verify evidence")
    expect(panel).to_contain_text("reserve control maps disagree")
    widths()
    assert not errors, errors
    browser.close()
    print("Passed calibrated decisions, study interventions, exports and 5 widths.")
