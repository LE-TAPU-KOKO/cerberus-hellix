"""Check domain comparison, reset, reliability, export and the native audit panel."""

import json

from playwright.sync_api import expect, sync_playwright

with sync_playwright() as pw:
    browser = pw.chromium.launch()
    page = browser.new_page(locale="en-US", viewport={"width": 1400, "height": 960})
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto("http://127.0.0.1:8731/?v=0.8")

    def click(name):
        page.get_by_role("button", name=name, exact=True).click(timeout=5000)

    def choose(name, key):
        page.get_by_label(name, exact=True).select_option(key)

    def widths():
        for width in [390, 768, 1024, 1280, 1400]:
            page.set_viewport_size({"width": width, "height": 950})
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"), width

    expect(page.locator(".caseHead")).to_contain_text("payments.api")
    click("Research lab")
    click("Domain shift")
    panel = page.locator(".domainLab")
    expect(panel).to_contain_text("321 / 651")
    expect(panel).to_contain_text("442")
    widths()
    page.screenshot(path=".hellix/domain-ui.png", full_page=True)
    choose("Test environment", "risk")
    choose("Transfer cohort", "first")
    expect(panel).to_contain_text("Recall cannot be estimated")
    choose("Transfer cohort", "reset")
    expect(panel).to_contain_text("0 / 9")
    choose("Test environment", "intrux")
    expect(panel).to_contain_text("0 / 2")
    choose("Measurement intervention", "clock")
    expect(panel).to_contain_text("0 / 69")
    choose("Additional cohort", "all")
    expect(panel).to_contain_text("212 / 1200")
    choose("Additional publication", "game")
    expect(panel).to_contain_text("14 / 439")
    choose("Reliability scenario", "stable")
    expect(panel).to_contain_text("144 / 199")
    choose("Replay period", "lag")
    choose("Reliability scenario", "outage")
    panel.locator("summary").click()
    expect(panel).to_contain_text("unavailable")
    widths()
    with page.expect_download() as out:
        click("Export results")
    data = json.loads(out.value.path().read_text())
    assert data["report"]["model_sha256"] == data["reset"]["model_sha256"]
    click("Inspect signed example")
    expect(page.locator(".selectDetail")).to_contain_text("no prior audit")
    expect(page.locator(".transferScore")).to_contain_text("shadow only")
    expect(page.locator(".decision .status")).to_have_text("Inconclusive")
    widths()
    assert not errors, errors
    browser.close()
    print("Passed domain comparisons, exports, signed audit, five widths.")
