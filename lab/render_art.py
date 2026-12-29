"""Render original Three.js artwork. Run with the development server on port 5173."""

from base64 import b64decode
from pathlib import Path

from playwright.sync_api import sync_playwright

out = Path("studio/public/art")
out.mkdir(exist_ok=True)
with sync_playwright() as pw:
    b = pw.chromium.launch(args=["--enable-unsafe-swiftshader"])
    for key in ["ready", "range", "live", "bank", "shop", "files", "access", "office", "lab"]:
        page = b.new_page()
        page.on("pageerror", lambda e: print(e))
        page.goto("http://127.0.0.1:5173/artwork.mjs")
        s = page.evaluate("async k=>(await import('/artwork.mjs')).render(k)", key)
        (out / (key + ".webp")).write_bytes(b64decode(s.split(",")[1]))
        print(key, len(s))
        page.close()
    b.close()
