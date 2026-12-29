"""Run against a built Studio served locally on port 8731."""

import json
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

with sync_playwright() as pw:
    browser = pw.chromium.launch()
    page = browser.new_page(viewport={"width": 1440, "height": 990})
    errors = []
    page.on("console", lambda m: errors.append(m.text[:120]) if m.type == "error" else None)
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto("http://127.0.0.1:8731/#studio")
    button = lambda name: page.get_by_role("button", name=name, exact=True)
    status = page.locator(".decision .status")
    expect(status).to_have_text("Impact confirmed")
    expect(page.locator(".record").nth(4)).to_contain_text("200 ·")
    Path(".hellix").mkdir(exist_ok=True)
    page.screenshot(path=".hellix/desktop.png", full_page=True)
    button("Verification 3 signed").click()
    expect(page.locator(".gates .pass")).to_have_count(6)
    button("Models Shadow").click()
    expect(page.locator(".drawer")).to_contain_text("Shadow experiment")
    button("Investigator").click()
    page.get_by_label("Source budget").select_option("1")
    button("Run investigation").click()
    expect(page.locator(".runLog")).to_contain_text("Budget exhausted")
    page.get_by_label("Source budget").select_option("7")
    button("Run investigation").click()
    expect(page.locator(".runLog")).to_contain_text("Escalate")
    expect(page.locator(".step")).to_have_count(5)
    page.screenshot(path=".hellix/investigator.png", full_page=True)
    button("Audit").click()
    expect(status).to_have_text("Attempted")
    with page.expect_download() as output:
        button("Export case").click()
    data = json.loads(output.value.path().read_text(encoding="utf8"))
    assert data["excluded_sources"] == ["Audit"] and "E-105" not in str(data)
    button("Reset replay").click()
    expect(status).to_have_text("Impact confirmed")
    page.get_by_role("slider").press("ArrowLeft")
    expect(status).to_have_text("Attempted")
    button("Reset replay").click()
    expect(status).to_have_text("Impact confirmed")
    page.locator(".decision .proofList").get_by_role("button", name="E-105", exact=True).click()
    expect(page.get_by_role("dialog")).to_contain_text("Ledger")
    page.keyboard.press("Escape")
    button("Services").click()
    expect(page.locator(".service")).to_have_count(8)
    page.screenshot(path=".hellix/services.png")
    button("catalog.api").click()
    expect(status).to_have_text("Benign")
    button("Research lab").click()
    expect(page.locator("tbody tr")).to_have_count(9)
    page.screenshot(path=".hellix/lab.png")
    button("Detection models").click()
    button("Transfer sample").click()
    expect(page.locator("table")).to_contain_text("0.2353")
    page.screenshot(path=".hellix/models.png")
    button("URL experiment").click()
    button("43").click()
    expect(page.locator(".plots")).to_contain_text("0.8023")
    page.screenshot(path=".hellix/experiment.png")
    button("Evidence").click()
    page.get_by_role("searchbox").fill("E-301")
    expect(page.locator(".record")).to_have_count(1)
    page.locator(".record").click()
    button("View case").click()
    expect(page.locator(".caseHead")).to_contain_text("inventory.api")
    button("Switch theme").click()
    for width in [1920, 1280, 768, 390]:
        page.set_viewport_size({"width": width, "height": 850})
        assert page.evaluate("document.documentElement.scrollWidth<=window.innerWidth"), width
    page.screenshot(path=".hellix/mobile.png", full_page=True)
    button("Import evidence").click()
    example = {
        "id": "test-1",
        "at": "2026-01-01T00:00:00Z",
        "transaction": "trial",
        "service": "fixture.api",
        "kind": "request",
        "detail": "<b>Untrusted</b>",
    }
    page.locator("input[type=file]").set_input_files(
        {"name": "test.jsonl", "mimeType": "text/plain", "buffer": json.dumps(example).encode()}
    )
    expect(page.locator(".caseHead")).to_contain_text("fixture.api")
    expect(page.locator(".record")).to_contain_text("<b>Untrusted</b>")
    expect(status).to_have_text("Inconclusive")
    button("Import evidence").click()
    multi = [
        {
            "name": "source-" + str(i) + ".jsonl",
            "mimeType": "text/plain",
            "buffer": json.dumps({**example, "id": "test-" + str(i), "kind": kind}).encode(),
        }
        for i, kind in enumerate(("request", "alert"))
    ]
    page.locator("input[type=file]").set_input_files(multi)
    expect(status).to_have_text("Attempted")
    expect(page.locator(".meta")).to_contain_text("2 native files")
    button("Investigator").click()
    button("Run investigation").click()
    expect(page.locator(".runLog")).to_contain_text("Investigate")
    assert page.evaluate("document.documentElement.scrollWidth<=window.innerWidth")
    button("Import evidence").click()
    linked = [dict(example, trace="same", id=str(i), transaction="tx-" + str(i)) for i in [1, 2]]
    page.locator("input[type=file]").set_input_files(
        {
            "name": "case.jsonl",
            "mimeType": "text/plain",
            "buffer": "\n".join(map(json.dumps, linked)).encode(),
        }
    )
    page.locator(".related button").click()
    expect(page.locator(".caseHead")).to_contain_text("tx-2")
    assert not errors, errors
    browser.close()
    print("Passed replay, export, inspection, lab, search, import, text safety and four widths.")
