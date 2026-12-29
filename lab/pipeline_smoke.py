"""Run an investigation, reopen evidence, verify a batch and compare budget limits."""

import json
from uuid import uuid4

from playwright.sync_api import expect, sync_playwright

with sync_playwright() as pw:
    browser = pw.chromium.launch()
    page = browser.new_page(locale="en-US", viewport={"width": 1400, "height": 960})
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto("http://127.0.0.1:8731/?v=0.21")

    def click(label):
        page.get_by_role("button", name=label, exact=True).click(timeout=5000)

    def widths():
        for w in (390, 768, 1024, 1280, 1400):
            page.set_viewport_size({"width": w, "height": 960})
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"), w

    expect(page.locator(".caseHead")).to_contain_text("payments.api")
    click("AI desk")
    output = page.locator(".pipeOutput")
    widths()
    click("Run pipeline")
    expect(output).to_contain_text("Impact confirmed")
    expect(output).to_contain_text("E-103")
    widths()
    page.screenshot(path=".hellix/pipeline.png", full_page=True)
    click("Source trace")
    expect(output).to_contain_text("Without Authorization")
    click("Coverage")
    expect(output).to_contain_text("Active flow learning")
    widths()
    click("Queue")
    expect(output).to_contain_text("HX-1032")
    click("Findings")
    output.get_by_role("button", name="E-103", exact=True).first.click()
    expect(page.get_by_role("dialog")).to_contain_text("E-103")
    click("View case")
    click("AI desk")
    page.get_by_label("Source budget").select_option("1")
    click("Run pipeline")
    expect(output).to_contain_text("budget exhausted")
    expect(output).not_to_contain_text("Impact confirmed")
    page.get_by_label("Source budget").select_option("7")
    page.get_by_label("Focus transaction").select_option("HX-1037")
    page.get_by_label("Require all three impact sources").check()
    click("Run pipeline")
    expect(output).to_contain_text("missing evidence")
    click("Research lab")
    click("Few labels")
    click("Replay batch audit")
    expect(page.locator(".recoveryPanel")).to_be_visible()
    click("AI desk")
    page.get_by_label("Recovery action").select_option("Y-A-Y-3-1")
    page.get_by_label("Strategy", exact=True).select_option("batch")
    click("Run pipeline")
    expect(output).to_contain_text("audited batch conflict")
    widths()
    with page.expect_download() as saved:
        click("Export run")
    result = json.loads(saved.value.path().read_text())
    assert result["recovery"]["reads"] == 2
    assert len(result["coverage"]) == 20
    page.screenshot(path=".hellix/pipeline-review.png", full_page=True)
    stream = "desk-" + uuid4().hex[:12]
    endpoint = "http://127.0.0.1:8731/api/"
    live = endpoint + "live/" + stream
    headers = {"Content-Type": "application/x-ndjson"}
    raw = {
        "id": "one",
        "transaction": stream,
        "service": "fixture.test",
        "kind": "request",
        "detail": "GET /view",
        "at": "2026-01-01T00:00:00Z",
    }
    revision = page.request.post(live, headers=headers, data=json.dumps(raw)).json()["revision"]
    try:
        click("Workspace")
        page.locator("article").filter(has_text=stream).get_by_text("Open feed").click(timeout=5000)
        expect(page.locator(".caseHead")).to_contain_text("fixture.test")
        click("AI desk")
        page.get_by_label("Save a local run receipt").check()
        click("Run pipeline")
        expect(output).to_contain_text("Receipt saved locally")
        page.get_by_label("Save a local run receipt").uncheck()
        click("Run pipeline")
        expect(output).to_contain_text("Earlier investigations · 1")
        revision = page.request.post(
            live, headers=headers, data=json.dumps({**raw, "kind": "alert", "id": "two"})
        ).json()["revision"]
        click("Run pipeline")
        expect(output).to_contain_text("Stream revision changed")
        page.get_by_text("New events available", exact=False).click(timeout=10000)
        expect(page.locator(".decision .status")).to_have_text("Attempted")
        click("AI desk")
        click("Run pipeline")
        expect(output).to_contain_text("Attempted")
        widths()
    finally:
        for row in page.request.get(endpoint + "receipts").json():
            if row["txn"] == stream:
                assert page.request.delete(endpoint + "receipts/" + row["id"]).ok
        assert page.request.delete(live + "?revision=" + str(revision)).ok
    assert not errors, errors
    browser.close()
    print(
        "Passed integrated investigation, citations, limits, batch recovery, export and five widths."
    )
