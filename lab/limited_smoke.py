"""Exercise a few-label replay and the frozen cross-publication study."""

import json

from playwright.sync_api import expect, sync_playwright

with sync_playwright() as pw:
    browser = pw.chromium.launch()
    page = browser.new_page(locale="en-US", viewport={"width": 1400, "height": 960})
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto("http://127.0.0.1:8731/?v=0.19")

    def click(label):
        page.get_by_role("button", name=label, exact=True).click(timeout=5000)

    def widths():
        for w in (390, 768, 1024, 1280, 1400):
            page.set_viewport_size({"width": w, "height": 960})
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"), w

    expect(page.locator(".caseHead")).to_contain_text("payments.api")
    click("Research lab")

    click("Few labels")
    lab = page.locator(".limitedLab")
    expect(lab).to_contain_text("1,111.8")
    expect(lab).to_contain_text("1,224 cases")
    widths()
    page.screenshot(path=".hellix/limited-study.png")
    page.get_by_label("Pilot labels").select_option("32")
    expect(lab).to_contain_text("1,416.92")
    page.get_by_label("Flow source behavior").select_option("copy")
    page.get_by_label("Transfer collection").select_option("nfbotiot")
    expect(lab).to_contain_text("632 cases")
    page.get_by_label("Witness behavior").select_option("copy")
    expect(lab).to_contain_text("Possible copying")
    page.get_by_label("Witness behavior").select_option("disguised")
    expect(lab).to_contain_text("Identical directions")
    page.get_by_label("Witness behavior").select_option("constant")
    expect(lab).to_contain_text("No observable diversity")
    page.get_by_label("Audit allowance").select_option("8")
    widths()
    with page.expect_download() as saved:
        click("Export batch study")
    data = json.loads(saved.value.path().read_text())
    assert set(data) == {"signed", "transfer", "local"}
    click("Replay batch audit")
    panel = page.locator(".recoveryPanel")
    click("Verify evidence")
    expect(panel).to_contain_text("review · audited batch conflict")
    expect(panel).to_contain_text("10.96%")
    expect(panel).to_contain_text("263 locked cases")
    widths()
    panel.screenshot(path=".hellix/limited-panel.png")
    with page.expect_download() as saved:
        click("Save verification")
    report = json.loads(saved.value.path().read_text())["result"]
    assert report["reads"] == 2 and report["batch"]["remaining"] == 73
    page.get_by_label("Read budget").select_option("1")
    click("Verify evidence")
    expect(panel).to_contain_text("two batch reads required")
    page.get_by_label("Payment or lead").select_option("Y-A-Y-2-1")
    click("Verify evidence")
    expect(panel).to_contain_text("outside review cohort")
    widths()
    assert not errors, errors
    browser.close()
    print("Passed finite audit study, decision receipts, five widths and exports.")
