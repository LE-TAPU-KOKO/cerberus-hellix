"""Exercise organizational trust replay and the frozen cross-publication study."""

import json

from playwright.sync_api import expect, sync_playwright

with sync_playwright() as pw:
    browser = pw.chromium.launch()
    page = browser.new_page(locale="en-US", viewport={"width": 1400, "height": 960})
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto("http://127.0.0.1:8731/?v=0.13")

    def click(label):
        page.get_by_role("button", name=label, exact=True).click(timeout=5000)

    def widths():
        for w in (390, 768, 1024, 1280, 1400):
            page.set_viewport_size({"width": w, "height": 960})
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"), w

    expect(page.locator(".caseHead")).to_contain_text("payments.api")
    click("Research lab")
    click("Coordination")
    box = page.locator(".coordinationLab")
    expect(box).to_contain_text("22 / 24")
    expect(box).to_contain_text("6 / 260")
    page.get_by_label("Coordination environment").select_option("majority")
    expect(box).to_contain_text("13 / 29")
    widths()
    page.screenshot(path=".hellix/coordination-study.png")
    page.get_by_label("Coordination population").select_option("unseen")
    expect(box).to_contain_text("12 / 13")
    page.get_by_label("Coordination population").select_option("all")
    expect(box).to_contain_text("24 / 51")
    page.get_by_label("Network history").select_option("both")
    expect(box).to_contain_text("0 / 7")
    box.locator("summary").click()
    expect(box).to_contain_text("repeated auditor")
    widths()
    with page.expect_download() as saved:
        click("Export coordination study")
    assert len(json.loads(saved.value.path().read_text())["signed"]["profiles"]) == 4
    click("Replay approvals")
    detail = page.locator(".trustDetail")
    expect(detail).to_contain_text("supplier control conflict")
    expect(detail).to_contain_text("org.parent")
    expect(page.locator(".decision .status")).to_have_text("Inconclusive")
    widths()
    detail.screenshot(path=".hellix/coordination-detail.png")
    page.get_by_title("Hide Audit", exact=True).click(timeout=5000)
    expect(page.locator(".intentDetail")).to_contain_text("receipt · missing")
    expect(detail).to_contain_text("supplier control conflict")
    click("Reset replay")
    for i, status in [
        (3, "dependent evidence sources"),
        (4, "audits uncertain"),
        (5, "organization missing"),
        (6, "undecided · reciprocal approvals"),
        (7, "audits adverse"),
        (8, "checks agree"),
        (2, "reciprocal approvals with adverse history"),
    ]:
        page.get_by_text(f"STEP-O-1-{i}", exact=True).first.click(timeout=5000)
        expect(detail).to_contain_text(status)
    detail.locator("summary").click()
    expect(detail).to_contain_text("5/10 recent")
    widths()
    detail.screenshot(path=".hellix/coordination-panel.png")
    click("Open earlier payment")
    expect(detail).to_contain_text("checks agree")
    assert not errors, errors
    browser.close()
    print("Passed coordination study, export, evidence replay, history and five widths.")
