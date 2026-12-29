"""Use a disposable server on loopback only. This check creates local training history."""

import json
from pathlib import Path
from playwright.sync_api import expect, sync_playwright

BASE = "http://127.0.0.1:8733/"

with sync_playwright() as pw:
    b = pw.chromium.launch()
    p = b.new_page(viewport={"width": 1366, "height": 768}, reduced_motion="reduce")
    p.set_default_timeout(8000)
    errors = []
    p.on("pageerror", lambda e: errors.append(str(e)))
    p.route("**/*", lambda r: r.continue_() if r.request.url.startswith(BASE) else r.abort())

    def button(s):
        return p.get_by_role("button", name=s, exact=True)

    def link(s):
        return p.get_by_role("link", name=s, exact=True)

    p.goto(BASE + "#protect")
    for hit in [False, True]:
        link("Intrusion detection lab").click()
        button("Start monitoring").click()
        for width in [360, 768, 1366]:
            p.set_viewport_size({"width": width, "height": 768})
            assert p.evaluate("document.documentElement.scrollWidth <= innerWidth")
        for name in ["My timetable", "Grade editor", "Grade editor", "Grade editor"]:
            button(name).click()
        expect(p.locator(".campRow")).to_have_count(4)
        expect(p.locator(".campStatus")).to_contain_text("No alert yet")
        if hit:
            button("Student records").click()
            button("Exam papers").click()
            expect(p.locator(".campStatus")).to_contain_text("Suspected unauthorized access")
        button("Stop & investigate").click()
        expected = "Attempted" if hit else "Inconclusive"
        expect(p.locator(".pFinding")).to_contain_text(expected)
        with p.expect_download() as down:
            button("Export session").click()
        doc = json.loads(down.value.path().read_text(encoding="utf8"))
        assert doc["portal"]["refs"] == (["WEB-04", "WEB-05", "WEB-06"] if hit else [])
        assert doc["result"]["outcome"] == expected
        p.reload()
        expect(p.locator(".pFinding")).to_contain_text(expected)
        button("What happened?").click()
        expect(p.locator(".pMessages")).to_contain_text("refused" if hit else "No IDS-01 alert")
        if hit:
            p.locator(".pMessages button").last.click()
            expect(p.get_by_role("dialog")).to_contain_text("Exam papers")
            p.keyboard.press("Escape")
            button("What evidence is missing?").click()
            expect(p.locator(".pMessages")).to_contain_text("independent audit")
        link("Open in Studio").click()
        expect(p.locator(".pipeOutput")).to_contain_text(expected)
        print(expected, doc["portal"], flush=True)
        p.goto(BASE + "#protect")
    assert not errors, errors
    b.close()
    p = pw.chromium.launch()
    a = p.new_page(viewport={"width": 375, "height": 810}, offline=True)
    a.goto(Path("review/Final/Practise.html").resolve().as_uri())
    for mode, count in [("quick", 10), ("film", 24), ("hard", 18), ("all", 60), ("random", 8)]:
        a.select_option("#mode", mode)
        a.evaluate(
            """n=>{
        for(let i=0;i<n;i++){
          if(el('show').hidden)throw Error('early end')
          el('show').click()
          if(el('answer').textContent.length<40||document.documentElement.scrollWidth>innerWidth)throw Error(i)
          el(i==0?'again':'good').click()
        }
        if(el('repeat').hidden)throw Error('failed repeat')
        el('repeat').click()
        el('show').click();el('good').click()
        if(!el('repeat').hidden||el('topic').textContent!='Round complete')throw Error('failed')
        }""",
            count,
        )
    print("Rehearsal passed offline")
    p.close()
