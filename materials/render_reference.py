#!/usr/bin/env python3
"""Render the reference screenshots that ship as visual input material.

The images are produced by driving the reference solution (solution/index.html)
in headless Chromium with `?test=1` (manual tick stepping, animations disabled)
and fixed scenarios, so the visual target and the reference implementation are
guaranteed to agree and are byte-reproducible.

    python materials/render_reference.py

Outputs:
    materials/reference/ref-01-idle.png      1280x720  READY overlay
    materials/reference/ref-02-lowtide.png   1280x720  low tide, wave 3, selected tower
    materials/reference/ref-03-hightide.png  1280x720  high tide, wave 4, submerged tide plots
    materials/reference/ref-04-victory.png   1280x720  VICTORY overlay
    materials/reference/ref-05-mobile.png    390x844 @2x  mobile gameplay
and refreshes materials/SHA256SUMS.
"""
from __future__ import annotations

import functools
import hashlib
import http.server
import socket
import socketserver
import threading
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
SOLUTION = ROOT / "solution"
OUT = ROOT / "materials" / "reference"
SEED = 20261222

LOW_TIDE = {
    "wave": 3, "phase": "wave", "tide": "low", "tick": 200, "waveStartTick": 500,
    "gold": 118, "lives": 18, "score": 312, "kills": 22, "leaked": 2,
    "selectedPlot": 5,
    "towers": [
        {"plot": 0, "type": "bolt", "level": 2},
        {"plot": 1, "type": "bolt", "level": 2},
        {"plot": 4, "type": "frost", "level": 1},
        {"plot": 5, "type": "mortar", "level": 1, "cooldown": 0},
        {"plot": 7, "type": "arc", "level": 1, "cooldown": 5},
        {"plot": 13, "type": "arc", "level": 1, "cooldown": 2},
        {"plot": 18, "type": "bolt", "level": 1, "cooldown": 0},
    ],
    "enemies": [
        {"id": 1, "type": "brute", "dist": 280, "hp": 118},
        {"id": 2, "type": "crawler", "dist": 430, "hp": 38},
        {"id": 3, "type": "crawler", "dist": 560, "hp": 52},
        {"id": 4, "type": "wisp", "dist": 720, "hp": 66},
        {"id": 5, "type": "crawler", "dist": 840, "hp": 24},
        {"id": 6, "type": "brute", "dist": 960, "hp": 150},
        {"id": 7, "type": "wisp", "dist": 1050, "hp": 40},
        {"id": 8, "type": "crawler", "dist": 1150, "hp": 60},
        {"id": 9, "type": "crawler", "dist": 1290, "hp": 44},
    ],
}

HIGH_TIDE = {
    "wave": 4, "phase": "wave", "tide": "high", "tick": 320, "waveStartTick": 900,
    "gold": 92, "lives": 17, "score": 486, "kills": 30, "leaked": 3,
    "selectedPlot": 13,
    "towers": [
        {"plot": 0, "type": "bolt", "level": 2},
        {"plot": 1, "type": "bolt", "level": 2},
        {"plot": 12, "type": "frost", "level": 1},
        {"plot": 13, "type": "arc", "level": 2, "cooldown": 0},
        {"plot": 15, "type": "mortar", "level": 1, "cooldown": 0},
        {"plot": 16, "type": "arc", "level": 1, "cooldown": 0},
        {"plot": 18, "type": "bolt", "level": 2, "cooldown": 0},
        {"plot": 19, "type": "mortar", "level": 2, "cooldown": 0},
    ],
    "enemies": [
        {"id": 1, "type": "runner", "dist": 160, "hp": 42},
        {"id": 2, "type": "runner", "dist": 300, "hp": 20},
        {"id": 3, "type": "shell", "dist": 450, "hp": 116},
        {"id": 4, "type": "runner", "dist": 520, "hp": 30},
        {"id": 5, "type": "shell", "dist": 640, "hp": 80},
        {"id": 6, "type": "wisp", "dist": 760, "hp": 60},
        {"id": 7, "type": "wisp", "dist": 880, "hp": 84},
        {"id": 8, "type": "shell", "dist": 980, "hp": 100},
        {"id": 9, "type": "wisp", "dist": 1080, "hp": 40},
        {"id": 10, "type": "runner", "dist": 1140, "hp": 42},
    ],
}

VICTORY = {
    "status": "victory", "wave": 6, "phase": "wave", "tide": "high", "tick": 876,
    "gold": 118, "lives": 16, "score": 993, "kills": 64, "leaked": 3,
    "towers": [
        {"plot": 0, "type": "bolt", "level": 2},
        {"plot": 1, "type": "bolt", "level": 2},
        {"plot": 9, "type": "bolt", "level": 1},
        {"plot": 11, "type": "arc", "level": 1},
        {"plot": 12, "type": "frost", "level": 1},
        {"plot": 13, "type": "arc", "level": 2},
        {"plot": 18, "type": "bolt", "level": 2},
        {"plot": 19, "type": "mortar", "level": 2},
    ],
    "enemies": [],
}


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def serve():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    httpd = socketserver.ThreadingTCPServer(("127.0.0.1", port), functools.partial(Quiet, directory=str(SOLUTION)))
    httpd.daemon_threads = True
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd, f"http://127.0.0.1:{port}"


def ready(page):
    page.wait_for_function("() => window.__TIDEFORGE__ && window.__TIDEFORGE_READY__", timeout=15000)


def boot(page, base, best=0):
    page.goto(f"{base}/index.html?seed={SEED}&test=1", wait_until="load")
    ready(page)
    page.evaluate("(b) => window.localStorage.setItem('tideforge.best', String(b))", best)
    page.goto(f"{base}/index.html?seed={SEED}&test=1", wait_until="load")
    ready(page)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    httpd, base = serve()
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True)

            # 01 idle (READY overlay) — 1280x720
            ctx = browser.new_context(viewport={"width": 1280, "height": 720}, device_scale_factor=1)
            page = ctx.new_page()
            page.goto(f"{base}/index.html?seed={SEED}&test=1", wait_until="load")
            ready(page)
            page.wait_for_timeout(250)
            page.screenshot(path=str(OUT / "ref-01-idle.png"))
            ctx.close()

            # 02 low tide gameplay — 1280x720
            ctx = browser.new_context(viewport={"width": 1280, "height": 720}, device_scale_factor=1)
            page = ctx.new_page()
            boot(page, base, 480)
            page.evaluate("(sc) => window.__TIDEFORGE__.loadScenario(sc)", LOW_TIDE)
            page.evaluate("() => window.__TIDEFORGE__.stepTicks(1)")
            page.wait_for_timeout(250)
            page.screenshot(path=str(OUT / "ref-02-lowtide.png"))
            ctx.close()

            # 03 high tide gameplay — 1280x720
            ctx = browser.new_context(viewport={"width": 1280, "height": 720}, device_scale_factor=1)
            page = ctx.new_page()
            boot(page, base, 480)
            page.evaluate("(sc) => window.__TIDEFORGE__.loadScenario(sc)", HIGH_TIDE)
            page.evaluate("() => window.__TIDEFORGE__.stepTicks(1)")
            page.wait_for_timeout(250)
            page.screenshot(path=str(OUT / "ref-03-hightide.png"))
            ctx.close()

            # 04 victory — 1280x720
            ctx = browser.new_context(viewport={"width": 1280, "height": 720}, device_scale_factor=1)
            page = ctx.new_page()
            boot(page, base, 993)
            page.evaluate("(sc) => window.__TIDEFORGE__.loadScenario(sc)", VICTORY)
            page.wait_for_timeout(250)
            page.screenshot(path=str(OUT / "ref-04-victory.png"))
            ctx.close()

            # 05 mobile gameplay — 390x844 @2x
            ctx = browser.new_context(
                viewport={"width": 390, "height": 844}, device_scale_factor=2,
                has_touch=True, is_mobile=True,
            )
            page = ctx.new_page()
            boot(page, base, 480)
            page.evaluate("(sc) => window.__TIDEFORGE__.loadScenario(sc)", HIGH_TIDE)
            page.evaluate("() => window.__TIDEFORGE__.stepTicks(1)")
            page.wait_for_timeout(250)
            page.screenshot(path=str(OUT / "ref-05-mobile.png"), full_page=True)
            ctx.close()
            browser.close()
    finally:
        httpd.shutdown()
        httpd.server_close()

    files = sorted([ROOT / "materials" / "data" / "game.json",
                    ROOT / "materials" / "design" / "tokens.json"] +
                   sorted(OUT.glob("ref-*.png")))
    lines = []
    for f in files:
        digest = hashlib.sha256(f.read_bytes()).hexdigest()
        lines.append(f"{digest}  {f.relative_to(ROOT).as_posix()}")
    (ROOT / "materials" / "SHA256SUMS").write_text("\n".join(lines) + "\n", encoding="utf-8")
    for f in sorted(OUT.glob("ref-*.png")):
        print(f"wrote {f.relative_to(ROOT)} ({f.stat().st_size} bytes)")
    print("wrote materials/SHA256SUMS")


if __name__ == "__main__":
    main()
