"""Exercise uncertainty reports, queue policies, and the signed fourth collector."""

import json

from playwright.sync_api import expect, sync_playwright

with sync_playwright() as pw:
    browser = pw.chromium.launch()
    page = browser.new_page(locale="en-US", viewport={"width": 1400, "height": 940})
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto("http://127.0.0.1:8731/?v=0.7")

    def click(name):
        page.get_by_role("button", name=name, exact=True).click(timeout=5000)

    def widths():
        for width in [390, 768, 1024, 1280, 1400]:
            page.set_viewport_size({"width": width, "height": 950})
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"), width

    expect(page.locator(".caseHead")).to_contain_text("payments.api")
    click("Research lab")
    click("Selective verification")
    box = page.locator(".selectLab")
    expect(box).to_contain_text("412 / 14,715")
    widths()
    page.screenshot(path=".hellix/selection.png", full_page=True)
    page.get_by_label("Verification cohort").select_option("first")
    expect(box).to_contain_text("12 / 172")
    page.get_by_label("Uncertainty policy").select_option("full")
    expect(box).to_contain_text("27,145")
    click("GUIDE · new sites")
    box.locator("summary").click()
    expect(box).to_contain_text("70 / 423")
    widths()
    click("Login datasets")
    page.get_by_label("Login publication").select_option("brady")
    expect(box).to_contain_text("18 / 100")
    click("Signed simulations")
    page.get_by_label("Verifier quality").select_option("missing")
    expect(box).to_contain_text("45 / 139")
    with page.expect_download() as info:
        click("Export study")
    assert len(json.loads(info.value.path().read_text())) == 4
    click("Replay verification")
    expect(page.locator(".caseHead")).to_contain_text("CHECK-4")
    expect(page.locator(".decision .status")).to_have_text("Inconclusive")
    detail = page.locator(".selectDetail")
    expect(detail).to_contain_text("Reply · conflict")
    widths()
    detail.screenshot(path=".hellix/estimate.png")
    page.get_by_text("CHECK-3", exact=True).first.click(timeout=4000)
    expect(detail).to_contain_text("Reply · missing")
    expect(detail).to_contain_text("undecided")
    assert not errors, errors
    browser.close()
    print("Passed selection reports, cohort switches, exports and signed checks at five widths.")
