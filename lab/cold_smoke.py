"""Exercise the external results, retention replay and signed cold-start sample."""

from pathlib import Path

from playwright.sync_api import expect, sync_playwright

with sync_playwright() as pw:
    browser = pw.chromium.launch()
    page = browser.new_page(viewport={"width": 1400, "height": 970})
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto("http://127.0.0.1:8731/?v=0.5")

    def click(label):
        page.get_by_role("button", name=label, exact=True).click()

    def widths():
        for width in [390, 768, 1024, 1280, 1400]:
            page.set_viewport_size({"width": width, "height": 970})
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), width

    expect(page.locator(".caseHead")).to_contain_text("payments.api")
    click("Research lab")
    click("Cold start")
    expect(page.locator(".coldLab")).to_contain_text("Only six")
    click("OpenSSH")
    expect(page.locator(".coldLab")).to_contain_text("1.7621")
    page.screenshot(path=".hellix/cold.png", full_page=True)
    page.get_by_label("History cohort").select_option("all")
    page.locator(".coldLab details summary").click()
    expect(page.locator(".coldLab details")).to_contain_text("0.4868")
    page.get_by_label("Context dataset").select_option("sessions")
    widths()
    click("Replay cold start")
    expect(page.locator(".caseHead")).to_contain_text("SESSION-118")
    if Path(".hellix/models/inductive-v1/graph.npz").exists():
        expect(page.locator(".originStudy")).to_contain_text("First sign-in for this account")
    expect(page.locator(".decision .status")).to_have_text("Inconclusive")
    widths()
    assert not errors, errors
    browser.close()
    print("Passed cold-start study, guard replay, signed sample and layout checks.")
