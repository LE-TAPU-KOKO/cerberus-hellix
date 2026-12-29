"""Exercise adaptive trust replay and the frozen cross-publication study."""

import json

from playwright.sync_api import expect, sync_playwright

with sync_playwright() as pw:
    browser = pw.chromium.launch()
    page = browser.new_page(locale="en-US", viewport={"width": 1400, "height": 960})
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto("http://127.0.0.1:8731/?v=0.17")

    def click(label):
        page.get_by_role("button", name=label, exact=True).click(timeout=5000)

    def widths():
        for w in (390, 768, 1024, 1280, 1400):
            page.set_viewport_size({"width": w, "height": 960})
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"), w

    expect(page.locator(".caseHead")).to_contain_text("payments.api")
    click("Research lab")

    click("Adaptive trust")
    lab = page.locator(".adaptiveLab")
    expect(lab).to_contain_text("It resolved no cases")
    slider = page.get_by_role("slider", name="Cost per completed audit")
    slider.fill("1")
    expect(lab).to_contain_text("2.249")
    slider.fill("0")
    widths()
    page.screenshot(path=".hellix/adaptive-study.png")
    page.get_by_label("Source integrity").select_option("switch")
    page.get_by_label("Trial interval").select_option("second")
    page.get_by_label("Evidence environment").select_option("phi")
    page.get_by_label("Signal intervention").select_option("switch")
    expect(lab).to_contain_text("10,000 cases")
    widths()
    with page.expect_download() as saved:
        click("Export trust study")
    assert (
        json.loads(saved.value.path().read_text())["trials"]["two"]["all"]["sparse"]["reads"] == 14
    )
    click("Replay adaptive trust")
    panel = page.locator(".recoveryPanel")
    expect(panel).to_contain_text("48 simulated prior audits")
    click("Verify evidence")
    expect(panel).to_contain_text("corroborated conflict within cost limit")
    expect(panel).to_contain_text("48 audited outcomes")
    widths()
    panel.screenshot(path=".hellix/adaptive-panel.png")
    page.get_by_label("Decision policy").select_option("expensive")
    click("Verify evidence")
    expect(panel).to_contain_text("0 of 3 reads")
    page.get_by_label("Decision policy").select_option("joint")
    click("Verify evidence")
    expect(panel).to_contain_text("22 matching audits")
    with page.expect_download() as saved:
        click("Save verification")
    proof = json.loads(saved.value.path().read_text())["result"]
    assert proof["audit_head"] and proof["assessment"]["mode"] == "joint"
    widths()
    assert not errors, errors
    browser.close()
    print("Passed audit replay, price changes, 5 widths, receipt and study export.")
