"""Browser smoke for the isolated synthetic identity sample."""

from pathlib import Path

from playwright.sync_api import expect, sync_playwright

with sync_playwright() as pw:
    browser = pw.chromium.launch()
    page = browser.new_page(viewport={"width": 1400, "height": 940})
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto("http://127.0.0.1:8731/?v=0.4")

    def click(label):
        page.get_by_role("button", name=label, exact=True).click()

    expect(page.locator(".caseHead")).to_contain_text("payments.api")
    click("Import evidence")
    click("Identity sample")
    expect(page.locator(".caseHead")).to_contain_text("SESSION-118")
    expect(page.locator(".graphHint")).to_contain_text("Different principals")
    expect(page.locator(".seq")).to_contain_text("New origin")
    if Path(".hellix/models/behavior-v1/weights.npz").exists():
        expect(page.locator(".seqGrid")).to_contain_text("GRU")
    expect(page.locator(".decision .status")).to_have_text("Inconclusive")
    page.screenshot(path=".hellix/identity.png")
    for width in [390, 768, 1024, 1280, 1400]:
        page.set_viewport_size({"width": width, "height": 940})
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"), width
        if width == 390:
            page.locator(".identity").screenshot(path=".hellix/identity-mobile.png")
    page.locator(".historyPath summary").click()
    expect(page.locator(".historyPath button")).to_have_count(5)
    page.locator(".earlier").filter(has_text="I-117").click()
    expect(page.locator(".caseHead")).to_contain_text("SESSION-117")
    click("Services")
    expect(page.locator(".services")).to_contain_text("Repeated signed denials · 1 leads")
    click("Evidence")
    page.get_by_role("searchbox").fill("station-4")
    expect(page.locator(".record")).to_have_count(6)
    click("Research lab")
    click("Behavior")
    expect(page.locator(".cohort")).to_contain_text("261")
    page.get_by_label("Account history").select_option("cold")
    click("RBA sign-ins")
    expect(page.locator(".cohort")).to_contain_text("15")
    page.locator(".lab details summary").click()
    expect(page.locator(".lab details")).to_contain_text("Edge familiarity")
    page.screenshot(path=".hellix/behavior.png", full_page=True)
    click("Open identity sample")
    expect(page.locator(".caseHead")).to_contain_text("SESSION-118")
    assert not errors, errors
    browser.close()
    print("Passed signed identity demo, origin pivot, search, services, responsive layouts.")
