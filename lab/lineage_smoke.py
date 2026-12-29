"""Exercise independent provenance replay and the frozen cross-publication study."""

import json

from playwright.sync_api import expect, sync_playwright

with sync_playwright() as pw:
    browser = pw.chromium.launch()
    page = browser.new_page(locale="en-US", viewport={"width": 1400, "height": 960})
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto("http://127.0.0.1:8731/?v=0.14")

    def click(label):
        page.get_by_role("button", name=label, exact=True).click(timeout=5000)

    def widths():
        for w in (390, 768, 1024, 1280, 1400):
            page.set_viewport_size({"width": w, "height": 960})
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"), w

    expect(page.locator(".caseHead")).to_contain_text("payments.api")
    click("Research lab")
    click("Provenance")
    box = page.locator(".lineageLab")
    expect(box).to_contain_text("19 / 19")
    expect(box).to_contain_text("187 / 207")
    expect(box).to_contain_text("9,293")
    widths()
    page.screenshot(path=".hellix/lineage-study.png")
    page.get_by_label("Provenance environment").select_option("three")
    expect(box).to_contain_text("0 of 19 marked")
    page.get_by_label("Provenance population").select_option("unseen")
    expect(box).to_contain_text("0 of 9 marked")
    page.get_by_label("Trial seed").select_option("2")
    page.get_by_label("Coalition history").select_option("sparse")
    expect(box).to_contain_text("55 / 243")
    box.locator("summary").click()
    expect(box).to_contain_text("fabrication")
    widths()
    with page.expect_download() as saved:
        click("Export provenance study")
    assert len(json.loads(saved.value.path().read_text())["signed"]["stress"]) == 52
    click("Replay provenance")
    detail = page.locator(".lineageDetail")
    expect(detail).to_contain_text("corroborated control conflict")
    expect(detail).to_contain_text("3 independent votes")
    expect(page.locator(".decision .status")).to_have_text("Inconclusive")
    detail.locator("summary").click()
    expect(detail).to_contain_text("origin-4")
    widths()
    detail.screenshot(path=".hellix/lineage-detail.png")
    page.get_by_title("Hide Audit", exact=True).click(timeout=5000)
    expect(page.locator(".intentDetail")).to_contain_text("receipt · missing")
    expect(detail).to_contain_text("corroborated control conflict")
    click("Reset replay")
    for i, status in [
        (12, "3 people"),
        (32, "undecided · approval cycle"),
        (40, "sources disagree"),
        (50, "insufficient independent"),
        (60, "1 independent vote"),
        (70, "independent sources agree"),
        (24, "5 people"),
    ]:
        page.get_by_text(f"STEP-N-{i}-1", exact=True).first.click(timeout=5000)
        expect(detail).to_contain_text(status)
    widths()
    detail.screenshot(path=".hellix/lineage-cycle.png")
    click("Open STEP-N-20-1")
    expect(detail).to_contain_text("independent sources agree")
    assert not errors, errors
    browser.close()
    print(
        "Passed provenance replay, linked cycles, source grouping, public comparisons, export and five widths."
    )
