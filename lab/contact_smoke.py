"""Exercise first-contact evidence and the public versus signed boundary."""

import json

from playwright.sync_api import expect, sync_playwright

with sync_playwright() as pw:
    browser = pw.chromium.launch()
    page = browser.new_page(locale="en-US", viewport={"width": 1400, "height": 950})
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto("http://127.0.0.1:8731/?v=0.9")

    def click(name):
        page.get_by_role("button", name=name, exact=True).click(timeout=5000)

    def widths():
        for width in (390, 768, 1024, 1280, 1400):
            page.set_viewport_size({"width": width, "height": 945})
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"), width

    expect(page.locator(".caseHead")).to_contain_text("payments.api")
    click("Research lab")
    click("First contact")
    box = page.locator(".contactLab")
    expect(box).to_contain_text("107 / 143")
    expect(box).to_contain_text("284")
    expect(box).to_contain_text("94.17%")
    widths()
    page.screenshot(path=".hellix/contact-study.png")
    page.get_by_label("Signed environment").select_option("valid")
    expect(box).to_contain_text("22 / 169")
    expect(box).to_contain_text("16.58%")
    box.locator("summary").click()
    expect(box).to_contain_text("enrollment revoked")
    page.get_by_label("First contact population").select_option("all")
    expect(box).to_contain_text("50 / 50")
    for site in ("investigator", "manager", "pay", "ehr", "baf"):
        page.get_by_label("First contact publication").select_option(site)
    expect(box).to_contain_text("999,641")
    widths()
    with page.expect_download() as output:
        click("Export evidence study")
    assert len(json.loads(output.value.path().read_text())["external"]) == 6
    click("Replay first contact")
    expect(page.locator(".caseHead")).to_contain_text("CONTACT-5")
    detail = page.locator(".contactDetail")
    expect(detail).to_contain_text("enrollment revoked")
    expect(page.locator(".decision .status")).to_have_text("Inconclusive")
    for i, status in [
        (4, "incomplete"),
        (3, "recovery within 24 hours"),
        (2, "active binding and team grant"),
    ]:
        page.get_by_text(f"CONTACT-{i}", exact=True).first.click(timeout=4000)
        expect(detail).to_contain_text(status)
    expect(detail.locator(".grantPath")).to_contain_text("operations")
    detail.locator("summary").click()
    widths()
    detail.screenshot(path=".hellix/contact-detail.png")
    assert not errors, errors
    browser.close()
    print(
        "Passed first-contact scenarios, external proxies, export and signed detail at five widths."
    )
