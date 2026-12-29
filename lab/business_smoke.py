"""Test the study, exact evidence and receipt isolation in the built Studio."""

import json

from playwright.sync_api import expect, sync_playwright

with sync_playwright() as pw:
    browser = pw.chromium.launch()
    page = browser.new_page(locale="en-US", viewport={"width": 1400, "height": 960})
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto("http://127.0.0.1:8731/?v=0.11")

    def click(label):
        page.get_by_role("button", name=label, exact=True).click(timeout=5000)

    def widths():
        for w in (390, 768, 1024, 1280, 1400):
            page.set_viewport_size({"width": w, "height": 960})
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"), w

    expect(page.locator(".caseHead")).to_contain_text("payments.api")
    click("Research lab")
    click("Business intent")
    box = page.locator(".businessLab")
    expect(box).to_contain_text("41 / 41")
    expect(box).to_contain_text("10,126")
    expect(box).to_contain_text("834.5")
    page.get_by_label("Payment environment").select_option("aligned")
    expect(box).to_contain_text("11 / 45")
    widths()
    page.screenshot(path=".hellix/business-study.png")
    page.get_by_label("Payment population").select_option("all")
    expect(box).to_contain_text("20 / 82")
    box.locator("summary").click()
    expect(box).to_contain_text("mandate differs")
    with page.expect_download() as saved:
        click("Export business study")
    assert len(json.loads(saved.value.path().read_text())["signed"]) == 4
    click("Replay payments")
    detail = page.locator(".businessDetail:not(.legitimacyDetail)")
    expect(detail).to_contain_text("Possible payment deception")
    expect(detail).to_contain_text("recipient different holder")
    expect(page.locator(".intentGrid")).to_contain_text("team-2")
    expect(page.locator(".decision .status")).to_have_text("Inconclusive")
    widths()
    page.locator(".intentDetail").screenshot(path=".hellix/business-detail.png")
    page.get_by_title("Hide Audit", exact=True).click(timeout=5000)
    expect(page.locator(".intentDetail")).to_contain_text("receipt · missing")
    expect(detail).to_contain_text("Possible payment deception")
    click("Reset replay")
    for i, status in [
        (2, "evidence aligned"),
        (3, "different holder"),
        (4, "quantity"),
        (5, "superseded"),
        (6, "Revision 2"),
        (7, "owner close"),
        (8, "withdrawn"),
    ]:
        page.get_by_text(f"STEP-B-1-{i}", exact=True).first.click(timeout=5000)
        expect(detail).to_contain_text(status)
    assert not errors, errors
    browser.close()
    print("Passed business study, eight signed payments, audit isolation, export and five widths.")
