"""Local end-to-end checks. Only create and remove this run's synthetic rows."""

import json
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from playwright.sync_api import expect, sync_playwright

root = Path(__file__).resolve().parents[1]
python = root / ".venv/Scripts/python.exe"
stream = "fixture-" + uuid4().hex[:12]
row = {
    "id": "first",
    "at": "2026-01-01T00:00:00Z",
    "transaction": stream,
    "service": "fixture.test",
    "kind": "request",
    "detail": "GET /receipt",
}
server = "http://127.0.0.1:8731"
with TemporaryDirectory() as folder, sync_playwright() as pw:
    file = Path(folder) / "test.jsonl"
    file.write_text(json.dumps(row) + "\n")
    browser = pw.chromium.launch()
    page = browser.new_page(viewport={"width": 1440, "height": 950})
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))

    def click(name):
        page.get_by_role("button", name=name, exact=True).click()

    def widths():
        for width in [390, 768, 1024, 1280, 1440]:
            page.set_viewport_size({"width": width, "height": 950})
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"), width

    page.goto(server + "/#studio")
    expect(page.locator(".decision .status")).to_have_text("Impact confirmed")
    click("Research lab")
    click("Transfer study")
    click("ECML 2007")
    page.get_by_label("Evaluation split").select_option("after")
    expect(page.locator("table.transfer")).to_contain_text("33.09%")
    page.get_by_text("Break down by request label").click()
    expect(page.locator("details table")).to_contain_text("LdapInjection")
    page.get_by_label("Fragment model").select_option("union")
    widths()
    page.screenshot(path=".hellix/transfer.png", full_page=True)
    click("Workspace")
    proc = subprocess.Popen(
        [
            str(python) if python.exists() else sys.executable,
            "-m",
            "hellix.forward",
            stream,
            str(file),
            "--follow",
        ],
        cwd=root,
    )
    try:
        item = page.locator("article").filter(has_text=stream)
        item.get_by_text("Open feed").click(timeout=12000)
        expect(page.locator(".decision .status")).to_have_text("Inconclusive")
        with file.open("a") as f:
            f.write(
                json.dumps({**row, "id": "second", "kind": "alert", "detail": "Synthetic alert"})
                + "\n"
            )
        page.get_by_text("New events available", exact=False).click(timeout=10000)
        expect(page.locator(".decision .status")).to_have_text("Attempted")
        click("Investigator")
        page.get_by_role("checkbox").check()
        click("Run investigation")
        expect(page.locator(".runLog")).to_contain_text("Missing evidence")
        page.get_by_text("Save investigation", exact=True).click()
        page.get_by_label("Review note").fill("Follow up with collector owner")
        page.get_by_label("Review status").select_option("Escalated")
        click("Save snapshot")
        expect(page.locator(".saveCase")).to_contain_text("Saved in Workspace")
        page.reload()
        click("Workspace")
        expect(
            page.locator(".note").filter(has_text="Follow up with collector owner").first
        ).to_be_visible()
        widths()
        if page.locator("article").count() == 2:
            page.screenshot(path=".hellix/workspace.png")
        expect(item.filter(has_text="Escalated")).to_contain_text("Withheld")
        item.get_by_text("Reopen").click()
        click("Investigator")
        expect(page.get_by_role("checkbox")).to_be_checked()
        page.get_by_role("checkbox").uncheck()
        click("Run investigation")
        expect(page.locator(".runLog")).to_contain_text("Same evidence")
        expect(page.locator(".decision .status")).to_have_text("Attempted")
        assert not errors, errors
    finally:
        proc.terminate()
        proc.wait(timeout=10)
        for saved in page.request.get(server + "/api/memory").json():
            if saved["txn"] == stream:
                assert page.request.delete(server + "/api/memory/" + saved["id"]).ok
        for feed in page.request.get(server + "/api/live").json():
            if feed["stream"] == stream:
                assert page.request.delete(
                    server + "/api/live/" + stream + "?revision=" + str(feed["revision"])
                ).ok
        browser.close()
    print(
        "Passed transfer, live follow, refresh, strict reads, persistence, recall and five widths."
    )
