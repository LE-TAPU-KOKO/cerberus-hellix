"""Run on an isolated loopback workstation on port 8732. Never starts a sensor."""

import json
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

base = "http://127.0.0.1:8732/"
Path(".hellix").mkdir(exist_ok=True)
with sync_playwright() as pw:
    browser = pw.chromium.launch()
    page = browser.new_page(locale="en-US", viewport={"width": 1360, "height": 920})
    page.set_default_timeout(6000)
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))

    def guard(route):
        if route.request.url.startswith(base):
            route.continue_()
        else:
            errors.append(route.request.url)
            route.abort()

    page.route("**/*", guard)

    def btn(s):
        return page.get_by_role("button", name=s, exact=True)

    def link(s):
        return page.get_by_role("link", name=s, exact=True)

    def widths():
        for w in (320, 390, 700, 768, 801, 960, 1024, 1360):
            page.set_viewport_size({"width": w, "height": 920})
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"), (page.url, w)

    def shot(s):
        page.screenshot(path=".hellix/range-" + s + ".png", full_page=True)

    def inspect():
        key = link("Open in Protect").get_attribute("href").split("/")[-1]
        assert key.startswith("range-") and key not in before
        saved.add(key)
        return page.request.get(base + "api/protect/" + key).json()

    def clean():
        for key in tuple(saved):
            assert page.request.post(
                base + "api/protect/delete", headers={"X-Hellix": "protect"}, data={"id": key}
            ).json()["deleted"]
            saved.remove(key)

    def initial():
        state = page.request.get(base + "api/protect").json()
        assert not state["active"] and len(state["sessions"]) < 10, "Use an isolated test database"
        return {r["id"] for r in state["sessions"]}

    before = initial()
    saved = set()
    page.goto(base)
    link("Range").click()
    expect(page.locator(".rxRooms a")).to_have_count(6)
    widths()
    shot("home")
    link("Start guided tour").click()
    btn("Start simulation").click()
    widths()
    shot("bank")
    btn("Hide guide").click()
    btn("Show guide").click()
    btn("Confirm transfer").click()
    btn("Pause").click()
    btn("Step").click()
    btn("Show all").click()
    btn("Discard simulation").click()
    expect(btn("Start simulation")).to_be_visible()
    assert initial() == before
    page.emulate_media(reduced_motion="reduce")
    count = 0
    for room in ("bank", "shop", "files", "access", "office", "lab"):
        page.goto(base + "#range/" + room + "/tour")
        expect(page.locator(".rxDevice")).to_be_visible()
        options = (
            ["learn"]
            if room == "lab"
            else page.locator(".rxScreen option").evaluate_all("opts=>opts.map(o=>o.value)")
        )
        for i, choice in enumerate(options):
            if i:
                page.goto(base + "#range/" + room + "/tour")
                expect(page.locator(".rxDevice")).to_be_visible()
            if room != "lab":
                page.get_by_label("Scenario", exact=True).select_option(choice)
            btn("Start simulation").click()
            if room == "lab":
                for label in ("Submit first round", "Lock labels"):
                    expect(btn(label)).to_be_visible()
                    for row in page.locator(".rxFlow").all():
                        sent = int(row.locator("p").inner_text().split(" ")[0].replace(",", ""))
                        row.get_by_role(
                            "button", name="Rare" if sent > 10000 else "Ordinary"
                        ).click()
                    btn(label).click()
            else:
                page.locator(".rxDevice .rxAction").click()
            if choice == "override":
                page.get_by_label("Prediction").select_option("Impact confirmed")
            btn("Stop & investigate").click()
            doc = inspect()
            result = doc["result"]
            headline = result["lesson"]["headline"]
            expect(page.locator(".rxResult h2")).to_have_text(headline)
            print(room, choice, headline, flush=True)
            assert doc["exercise"]["choice"] == choice
            if not i:
                widths()
                shot(room + "-result")
                if room != "lab":
                    assert "/tour" in page.locator(".rxAfter a").get_attribute("href")
                else:
                    assert headline == "8 / 8 labels"
            if choice == "override":
                expect(page.locator(".rxResult")).to_contain_text("Prediction matched")
                btn("Withhold R-BC10000-6").click()
                expect(page.locator(".rxResult h2")).to_have_text("Attempted")
                assert inspect()["exercise"]["omit"] == ["R-BC10000-6"]
                shot("challenge")
                link("Open in Protect").click()
                link("Back to Range").click()
                expect(page.locator(".rxChange")).to_contain_text("Impact confirmed")
                expect(page.locator(".rxResult h2")).to_have_text("Attempted")
                page.reload()
                expect(page.locator(".rxResult h2")).to_have_text("Attempted")
                btn("Restore all records").click()
                expect(page.locator(".rxResult h2")).to_have_text("Impact confirmed")
                assert inspect()["result"]["snapshot"] == result["snapshot"]
            if choice == "parent":
                expect(page.locator(".rxResult")).to_contain_text("Organization links")
            if not i or choice == "parent":
                study = {
                    "access": "First contact",
                    "office": "Coordination" if choice == "parent" else "Legitimacy",
                    "lab": "Rare attacks",
                }.get(room, "Source removal")
                page.locator('.rxResult a[href$="/lab"]').click()
                expect(page.locator(".modes [aria-pressed=true]")).to_have_text(study)
                link("Protect").click()
                link("Back to Range").click()
            if choice == "match":
                link("Inspect in Studio").click()
                expect(page.locator(".pipeOutput")).to_contain_text("3 local rule matches")
                link("Protect").click()
            else:
                link("Open in Protect").click()
            expect(page.locator(".rxSaved")).to_contain_text(headline)
            link("Back to Range").click()
            expect(page.locator(".rxResult h2")).to_have_text(headline)
            assert inspect()["result"]["snapshot"] == result["snapshot"]
            link("Open in Protect").click()
            if not i:
                widths()
                with page.expect_download() as exported:
                    btn("Export session").click()
                copy = json.loads(exported.value.path().read_text(encoding="utf8"))
                assert copy["result"]["snapshot"] == result["snapshot"]
            btn("What happened?").click()
            expect(page.locator(".pMessages")).to_contain_text(headline)
            btn("What should I do next?").click()
            expect(page.locator(".pMessages")).to_contain_text(
                {
                    "bank": "policy decision",
                    "shop": "order record",
                    "files": "file fingerprint",
                    "access": "enrollment change",
                    "office": "supplier",
                    "lab": "separate audit",
                }[room]
            )
            link("Open in Studio").click()
            desk = page.locator(".pipeOutput")
            expect(desk).to_contain_text(result["outcome"])
            if choice == "match":
                expect(desk).to_contain_text("3 local rule matches")
            if room == "lab":
                expect(desk).to_contain_text("8 labels")
            if not i:
                widths()
            assert not errors, errors
            link("Range").click()
            expect(page.locator(".rxRooms")).to_be_visible()
            clean()
            count += 1
    assert count == 26 and initial() == before and not errors
    browser.close()
    print(
        "Passed 26 simulations, two evidence changes, Protect, assistant, exports, Studio and eight widths. Loopback only."
    )
