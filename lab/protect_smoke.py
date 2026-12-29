"""Exercise Protect on a disposable loopback workstation with explicit sensor opt-in."""

import argparse
import json
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument(
    "--live",
    action="store_true",
    help="Monitor authorized local packet metadata on the default adapter during this test",
)
parser.add_argument("--port", type=int, default=8732)
args = parser.parse_args()
base = f"http://127.0.0.1:{args.port}/"
Path(".hellix").mkdir(exist_ok=True)
with sync_playwright() as pw:
    browser = pw.chromium.launch()
    page = browser.new_page(viewport={"width": 1360, "height": 940})
    page.set_default_timeout(7000)
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))

    def btn(label):
        return page.get_by_role("button", name=label, exact=True)

    def link(label):
        return page.get_by_role("link", name=label, exact=True)

    def widths():
        for w in (320, 390, 700, 768, 1024, 1360):
            page.set_viewport_size({"width": w, "height": 940})
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), (
                w,
                page.url,
            )

    def ask(label, answer):
        btn(label).click()
        expect(page.locator(".pMessages")).to_contain_text(answer)

    def shot(name):
        page.screenshot(path=".hellix/protect-" + name + ".png", full_page=True)

    def remove():
        link("History").click()
        page.locator(".pSession button").first.click()
        btn("Delete permanently").click()
        expect(page.get_by_role("dialog")).to_have_count(0)
        link("Overview").click()

    initial = page.request.get(base + "api/protect").json()
    assert not initial["active"] and len(initial["sessions"]) < 20, "Use an isolated test database"
    page.goto(base)
    expect(btn("Start protection")).to_be_visible()
    widths()
    shot("home")
    ask("Is my data private?", "local SQLite")
    link("Settings").click()
    page.get_by_label("Automatic stop").select_option("5")
    widths()
    link("Done").click()
    btn("Try a demo").click()
    expect(page.locator(".pFinding")).to_contain_text("Impact confirmed")
    expect(page.locator(".pReport")).to_contain_text("8 local rule matches")
    ask("Explain simply", "bank statement")
    page.locator(".pMessages").get_by_text("E-105").click()
    expect(page.get_by_role("dialog")).to_contain_text("Ledger committed")
    btn("Close").click()
    ask("What evidence is missing?", "Without Audit")
    btn("Pipeline map").click()
    expect(page.locator(".stageGrid button")).to_have_count(8)
    widths()
    shot("demo")
    with page.expect_download() as saved:
        btn("Export session").click()
    report = json.loads(saved.value.path().read_text(encoding="utf-8"))
    assert report["result"]["outcome"] == "Impact confirmed"
    with page.expect_download() as saved:
        btn("SysReptor JSON").click()
    text = saved.value.path().read_text(encoding="utf-8")
    assert "Simulation" in text and "E-105" not in text
    page.emulate_media(media="print")
    printed = page.locator("body").inner_text()
    assert "REVIEW DRAFT" in printed and "Session summary" in printed and "E-105" not in printed, (
        printed[:120]
    )
    assert page.pdf(format="A4").startswith(b"%PDF")
    page.emulate_media(media="screen")
    link("Open in Studio").click()
    expect(page.locator(".pipeOutput")).to_contain_text("Impact confirmed")
    expect(page.locator(".pipeOutput")).to_contain_text("8 local rule matches")
    widths()
    link("Protect").click()
    expect(page.locator(".pFinding")).to_contain_text("Impact confirmed")
    page.locator(".pList button").filter(has_text="Blocked").first.click()
    expect(page.locator(".pFinding h1")).to_have_text("Blocked")
    page.reload()
    expect(page.locator(".pFinding h1")).to_have_text("Blocked")
    link("AI assistant").click()
    page.get_by_label("Conversation context").select_option(report["id"])
    ask("What happened?", "Blocked")
    widths()
    remove()
    if args.live:
        try:
            for mode in ["packets", "sockets"]:
                if mode == "sockets":
                    link("Settings").click()
                    page.get_by_label("Sensor", exact=True).select_option("tcp")
                    link("Done").click()
                elif initial["sensors"][0]["mode"] != "packets":
                    continue
                btn("Start protection").click()
                expect(btn("Stop & investigate")).to_be_visible()
                page.reload()
                expect(page.locator(".pLive")).to_contain_text("Live activity")
                expect(page.locator(".pActivity").first).to_be_visible(timeout=20000)
                widths()
                if mode == "packets":
                    link("Studio").click()
                    page.locator(".protectNotice").click()
                    expect(page.locator(".pLive")).to_be_visible()
                shot(mode)
                btn("Stop & investigate").click()
                expect(page.locator(".pFinding")).to_contain_text("inconclusive")
                ask("How many packets?", "Driver drops")
                widths()
                shot(mode + "-report")
                link("Open in Studio").click()
                expect(page.locator(".pipeOutput")).to_contain_text("Inconclusive")
                link("Protect").click()
                expect(page.locator(".pFinding")).to_be_visible()
                remove()
                print("Passed", mode, "live monitoring and report.")
            btn("Start protection").click()
            btn("Discard").click()
            btn("Stop and discard").click()
            expect(btn("Start protection")).to_be_visible()
        finally:
            active = page.request.get(base + "api/protect/live").json()["active"]
            if active:
                page.request.post(
                    base + "api/protect/discard",
                    headers={"X-Hellix": "protect"},
                    data={"id": active["id"]},
                )
    assert not errors, errors
    assert page.request.get(base + "api/protect").json()["sessions"] == initial["sessions"]
    browser.close()
print(
    "Passed Protect, assistant, context change, citations, exports, Studio, history, deletion, six widths."
)
