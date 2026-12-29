"""Exercise active learning, variable budgets and results across five unseen collections."""

import json

from playwright.sync_api import expect, sync_playwright

with sync_playwright() as pw:
    browser = pw.chromium.launch()
    page = browser.new_page(locale="en-US", viewport={"width": 1400, "height": 960})
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto("http://127.0.0.1:8731/?v=0.20")

    def click(label):
        page.get_by_role("button", name=label, exact=True).click(timeout=5000)

    def widths():
        for w in (390, 768, 1024, 1280, 1400):
            page.set_viewport_size({"width": w, "height": 960})
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"), w

    expect(page.locator(".caseHead")).to_contain_text("payments.api")
    click("Research lab")

    click("Rare attacks")
    lab = page.locator(".rareLab")
    expect(lab).to_contain_text("15.6")
    expect(lab).to_contain_text("17.26%")
    widths()
    lab.screenshot(path=".hellix/rare-study.png")
    page.get_by_label("Training labels").select_option("32")
    expect(lab).to_contain_text("5.94")
    page.get_by_label("Evaluation sample").select_option("repeat")
    expect(page.get_by_label("Training labels")).to_be_disabled()
    expect(lab).to_contain_text("56.8%")
    page.get_by_label("Rare collection").select_option("lit")
    expect(lab).to_contain_text("0.28")
    page.get_by_label("Evaluation sample").select_option("natural")
    expect(lab).to_contain_text("4 positives among 2,048")
    widths()
    with page.expect_download() as export:
        click("Export rare study")
    assert len(json.loads(export.value.path().read_text())["repeats"]) == 5
    click("Start practice")
    expect(lab).to_contain_text("0 / 16 labeled")
    for n in (4, 8, 12, 16):
        click("Reveal four labels")
        expect(lab).to_contain_text(f"{n} / 16 labeled")
        if n == 4:
            expect(lab).to_contain_text("uncertainty")
            widths()
            lab.screenshot(path=".hellix/rare-round.png")
    click("Draw audit sample")
    click("Finish audit")
    expect(lab).to_contain_text("sent to review")
    lab.locator("summary").click()
    widths()
    with page.expect_download() as receipt:
        click("Save practice receipt")
    output = json.loads(receipt.value.path().read_text())
    assert output["synthetic"] and len(output["rounds"]) == 4
    decision = output["reply"]
    assert decision["stage"] == "advisory only" and len(decision["hypotheses"]) == 20
    assert decision["deferred"] + len(decision["review"]) + decision["assessment"]["audited"] == 512
    print(decision["hits"], decision["candidates"], decision["assessment"]["flags"])
    click("Reset")
    expect(lab).to_contain_text("Start practice")
    browser.close()
    assert not errors, errors
    print("Passed rare-event study, labeling, audits, exports and five widths.")
