"""Verify moving frames, user override and graceful degradation in a local browser."""

import io
from pathlib import Path

from PIL import Image, ImageChops, ImageStat
from playwright.sync_api import expect, sync_playwright

base = "http://127.0.0.1:8731/?v=0.25-motion#"
Path(".hellix").mkdir(exist_ok=True)


def check(pw, args, mode):
    b = pw.chromium.launch(args=args)
    p = b.new_page(reduced_motion="reduce", viewport={"width": 1360, "height": 800})
    errors = []
    p.on("pageerror", lambda exc: errors.append(str(exc)))
    hero = p.locator(".artifact")

    def sample():
        return Image.open(io.BytesIO(hero.screenshot())).convert("RGB")

    def verify(expected):
        expect(hero).to_have_attribute("data-motion", expected, timeout=12000)
        p.wait_for_timeout(500)
        a = sample()
        p.wait_for_timeout(850)
        diff = sum(ImageStat.Stat(ImageChops.difference(a, sample())).mean) / 3
        print(mode, expected, p.url.split("#")[-1], round(diff, 2), flush=True)
        assert diff == 0 if expected == "paused" else diff > 1.4

    p.goto(base + "range")
    verify("paused")
    p.get_by_role("button", name="Play 3D").click()
    verify(mode)
    p.screenshot(path=f".hellix/motion-{mode}.png")
    p.goto(base + "protect")
    p.reload()
    verify(mode)
    p.get_by_role("button", name="Pause 3D").click()
    verify("paused")
    p.emulate_media(reduced_motion="no-preference")
    verify(mode)
    p.set_viewport_size({"width": 375, "height": 800})
    verify(mode)
    if mode == "webgl":
        hero.locator("canvas").evaluate(
            "c=>c.getContext('webgl2').getExtension('WEBGL_lose_context').loseContext()"
        )
        verify("canvas")
    p.screenshot(path=f".hellix/motion-phone-{mode}.png")
    assert not errors, errors
    b.close()


with sync_playwright() as pw:
    for args, mode in [(["--enable-unsafe-swiftshader"], "webgl"), (["--disable-webgl"], "canvas")]:
        check(pw, args, mode)
