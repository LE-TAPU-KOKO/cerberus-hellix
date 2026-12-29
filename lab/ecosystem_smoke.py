"""Exercise tools, progress, reduced evidence, redaction and HAR import in Chromium."""

import json

from playwright.sync_api import expect, sync_playwright

with sync_playwright() as pw:
    browser = pw.chromium.launch()
    page = browser.new_page(locale="en-US", viewport={"width": 1400, "height": 960})
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto("http://127.0.0.1:8731/?v=0.22")

    def click(label):
        page.get_by_role("button", name=label, exact=True).click(timeout=5000)

    def widths():
        for w in (390, 768, 1024, 1280, 1400):
            page.set_viewport_size({"width": w, "height": 960})
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"), w

    expect(page.locator(".caseHead")).to_contain_text("payments.api")
    click("AI desk")
    click("Run tool demo")
    out = page.locator(".pipeOutput")
    expect(out).to_contain_text("Impact confirmed")
    expect(out).to_contain_text("8 local rule matches")
    widths()
    click("Pipeline map")
    page.locator(".stageGrid button").filter(has_text="Detection rules").click()
    expect(page.locator(".stageNote")).to_contain_text("7 attachments")
    expect(page.locator(".stageNote")).to_contain_text("8 matches")
    widths()
    page.screenshot(path=".hellix/ecosystem.png", full_page=True)
    click("Compare results")
    expect(page.locator(".comparison")).to_contain_text("Impact suspected")
    expect(page.locator(".comparison")).to_contain_text("Attempted")
    widths()
    click("Tools")
    expect(out).to_contain_text("1 shared file digest")
    expect(out).to_contain_text("7 accepted")
    expect(out).to_contain_text("Attachments 1, 2, 3, 4")
    page.locator(".toolView details summary").first.click()
    with page.expect_download() as saved:
        click("Export manifest")
    doc = json.loads(saved.value.path().read_text())
    assert len(doc["imports"]) == 7 and "content" not in doc["imports"][0]
    page.get_by_text("Decode a value locally").click()
    page.get_by_label("Recipe input").fill("T0s%3D")
    click("Add step")
    expect(page.locator(".recipe code").last).to_have_text("OK")
    widths()
    click("Report")
    widths()
    with page.expect_download() as saved:
        click("SysReptor JSON")
    text = saved.value.path().read_text(encoding="utf-8")
    assert "Impact confirmed" in json.loads(text)["data"]["title"]
    assert all(i not in text for i in ("E-101", "HX-1042", "payments.api", "T0s"))
    page.emulate_media(media="print")
    printed = page.locator("body").inner_text()
    assert "REVIEW DRAFT" in printed and "payments.api" not in printed and "E-103" not in printed, (
        printed[:250]
    )
    assert page.pdf(format="A4").startswith(b"%PDF")
    page.emulate_media(media="screen")
    click("Import evidence")
    har = {
        "log": {
            "version": "1.2",
            "entries": [
                {
                    "startedDateTime": "2026-01-01T00:00:00Z",
                    "time": 4,
                    "request": {
                        "method": "GET",
                        "url": "https://shop.example/private?token=NEVERSAVE",
                        "cookies": [{"name": "token", "value": "NEVERSAVE"}],
                    },
                    "response": {"status": 503},
                }
            ],
        }
    }
    page.locator('input[accept*=".har"]').set_input_files(
        {"name": "demo.har", "mimeType": "application/json", "buffer": json.dumps(har).encode()}
    )
    expect(page.locator(".caseHead")).to_contain_text("shop.example")
    click("AI desk")
    page.locator(".toolAttach summary").click()
    page.locator(".toolAttach select").first.select_option("trufflehog")
    page.get_by_label("Tool version").fill("3.1.0")
    page.get_by_label("Tool evidence file").set_input_files(
        {
            "name": "sample.json",
            "mimeType": "application/json",
            "buffer": b'{"DetectorName":"example","Verified":false,"Raw":"NEVERSAVE"}',
        }
    )
    expect(page.locator(".toolAttach summary")).to_contain_text("1")
    widths()
    click("Run pipeline")
    expect(out).to_contain_text("2 local rule matches")
    click("Tools")
    expect(out).to_contain_text("Server error")
    expect(out).to_contain_text("Reported credential")
    with page.expect_download() as saved:
        click("Export run")
    text = saved.value.path().read_text(encoding="utf-8")
    assert "NEVERSAVE" not in text and "/private" not in text
    assert json.loads(text)["ecosystem"]["imports"][0]["version"] == "3.1.0"
    assert not errors, errors
    browser.close()
print(
    "Passed streaming, comparison, file import, HAR, recipe, metadata, report, PDF and five widths."
)
