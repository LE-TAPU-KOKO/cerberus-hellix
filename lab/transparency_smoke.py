"""Exercise evidence completeness replay and the frozen cross-publication study."""

import json

from playwright.sync_api import expect, sync_playwright

with sync_playwright() as pw:
    browser = pw.chromium.launch()
    page = browser.new_page(locale="en-US", viewport={"width": 1400, "height": 960})
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto("http://127.0.0.1:8731/?v=0.15")

    def click(label):
        page.get_by_role("button", name=label, exact=True).click(timeout=5000)

    def widths():
        for w in (390, 768, 1024, 1280, 1400):
            page.set_viewport_size({"width": w, "height": 960})
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"), w

    expect(page.locator(".caseHead")).to_contain_text("payments.api")
    click("Research lab")
    click("Transparency")
    box = page.locator(".transparencyLab")
    expect(box).to_contain_text("dissent missing")
    expect(box).to_contain_text("2,048 / 2,048")
    widths()
    page.screenshot(path=".hellix/transparency-study.png")
    page.get_by_label("Delivery condition").select_option("replacement")
    expect(box).to_contain_text("substitution")
    page.get_by_label("Registry behavior").select_option("fabrication")
    page.get_by_label("Compromised issuers").select_option("5")
    expect(box).to_contain_text("complete · 1")
    box.locator("summary").click()
    expect(box).to_contain_text("1 of 10")
    widths()
    with page.expect_download() as saved:
        click("Export transparency study")
    assert len(json.loads(saved.value.path().read_text())["signed"]["conditions"]) == 48
    click("Replay transparency")
    detail = page.locator(".logDetail")
    expect(detail).to_contain_text("only contrary reports disappeared")
    expect(page.locator(".lineageDetail")).to_contain_text("independent sources agree")
    expect(page.locator(".decision .status")).to_have_text("Inconclusive")
    expect(detail.locator('[data-gap="true"]')).to_have_count(2)
    detail.locator("summary").click()
    expect(detail).to_contain_text("monitor-D")
    widths()
    detail.screenshot(path=".hellix/transparency-detail.png")
    page.get_by_title("Hide Audit", exact=True).click(timeout=5000)
    expect(page.locator(".intentDetail")).to_contain_text("receipt · missing")
    expect(detail).to_contain_text("dissent missing")
    click("Reset replay")
    for i, status in enumerate(
        [
            "registration gap",
            "unresolved evidence conflict",
            "substitution",
            "unresolved evidence conflict",
            "unanimous control conflict",
            "complete and consistent",
            "complete and consistent",
            "delivery gap",
        ],
        1,
    ):
        page.get_by_text(f"STEP-Z-{i}-1", exact=True).first.click(timeout=5000)
        expect(detail).to_contain_text(status)
    widths()
    assert not errors, errors
    browser.close()
    print("Passed log replay, nine cases, export, signed checkpoint and five widths.")
