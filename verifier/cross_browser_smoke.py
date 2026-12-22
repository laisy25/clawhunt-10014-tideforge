#!/usr/bin/env python3
"""Cross-browser smoke test for the TIDEFORGE reference build.

Chromium is the full acceptance browser (verifier); this smoke test additionally
runs the same deterministic scenario in Firefox and checks that boot, build,
tick stepping and snapshot state agree. WebKit is not included (not installed /
not supported on Windows in this environment).

    python verifier/cross_browser_smoke.py
"""
from __future__ import annotations

import functools
import http.server
import json
import socket
import socketserver
import sys
import threading
from pathlib import Path

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SOLUTION = ROOT / "solution"
EVIDENCE = ROOT / "evidence"
SHOTS = EVIDENCE / "screenshots"
SCENARIO = {
    "wave": 3, "phase": "wave", "tide": "low", "tick": 0, "waveStartTick": 999,
    "gold": 300, "lives": 20, "score": 0,
    "towers": [
        {"plot": 0, "type": "bolt", "level": 2},
        {"plot": 13, "type": "arc", "level": 1},
        {"plot": 18, "type": "bolt", "level": 1},
    ],
    "enemies": [
        {"id": 1, "type": "brute", "dist": 560, "hp": 170},
        {"id": 2, "type": "crawler", "dist": 840, "hp": 60},
        {"id": 3, "type": "wisp", "dist": 1000, "hp": 80},
    ],
}


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def run_browser(pw, name, base, shot_path):
    browser = pw[name].launch(headless=True)
    ctx = browser.new_context(viewport={"width": 1280, "height": 720}, device_scale_factor=1)
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append("pageerror: " + str(e)))
    page.on("console", lambda m: errors.append("console.error: " + m.text) if m.type == "error" else None)
    page.goto(base + "/index.html?seed=20261222&test=1", wait_until="load")
    page.wait_for_function("() => window.__TIDEFORGE__ && window.__TIDEFORGE_READY__", timeout=20000)
    page.evaluate("() => window.__TIDEFORGE__.start()")
    page.evaluate("(sc) => window.__TIDEFORGE__.loadScenario(sc)", SCENARIO)
    page.evaluate("() => window.__TIDEFORGE__.stepTicks(30)")
    snap = page.evaluate("() => window.__TIDEFORGE__.snapshot()")
    page.wait_for_timeout(150)
    page.screenshot(path=str(shot_path))
    ctx.close()
    browser.close()
    return snap, errors


def strip(snap):
    out = dict(snap)
    out.pop("best", None)
    return out


def main():
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    SHOTS.mkdir(parents=True, exist_ok=True)
    port = free_port()
    httpd = socketserver.ThreadingTCPServer(("127.0.0.1", port), functools.partial(Quiet, directory=str(SOLUTION)))
    httpd.daemon_threads = True
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{port}"
    results = {}
    try:
        with sync_playwright() as pw:
            for name in ("chromium", "firefox"):
                try:
                    snap, errors = run_browser(pw, name, base, SHOTS / f"{name}-1280x720.png")
                    results[name] = {"ok": True, "errors": errors, "snapshot": strip(snap)}
                except Exception as exc:  # noqa: BLE001
                    results[name] = {"ok": False, "error": str(exc)[:300]}
    finally:
        httpd.shutdown()
        httpd.server_close()

    lines = ["TIDEFORGE cross-browser smoke (ClawHunt #10014)", ""]
    for name in ("chromium", "firefox"):
        r = results[name]
        if not r["ok"]:
            lines.append(f"- {name}: FAILED to run — {r['error']}")
            continue
        s = r["snapshot"]
        lines.append(f"- {name}: boot OK, errors={len(r['errors'])}, tick={s['tick']}, status={s['status']}, wave={s['wave']}, "
                     f"gold={s['gold']}, lives={s['lives']}, score={s['score']}, kills={s['kills']}, "
                     f"enemies={len(s['enemies'])}, towers={len(s['towers'])}")
        for e in r["errors"][:3]:
            lines.append(f"    error: {e}")
    both = results.get("chromium", {}).get("ok") and results.get("firefox", {}).get("ok")
    if both:
        a = results["chromium"]["snapshot"]
        b = results["firefox"]["snapshot"]

        # compare nested state loosely (dist floats) by JSON after rounding dist
        def norm(s):
            s = json.loads(json.dumps(s))
            for e in s.get("enemies", []):
                e["dist"] = round(e["dist"], 6)
                e["x"] = round(e["x"], 6)
                e["y"] = round(e["y"], 6)
            return s

        na, nb = norm(a), norm(b)
        nd = [k for k in sorted(set(na) | set(nb)) if k != "seed" and na.get(k) != nb.get(k)]
        lines.append("")
        lines.append(f"state parity (chromium vs firefox): {'MATCH' if not nd else 'DIFF ' + str(nd)}")
        ok = not nd and not results["chromium"]["errors"] and not results["firefox"]["errors"]
    else:
        lines.append("")
        lines.append("state parity: SKIPPED (a browser failed to run)")
        ok = False
    lines.append("")
    lines.append("notes: Chromium is the full acceptance browser (verifier/run_verifier.py); Firefox is a smoke check only;")
    lines.append("       WebKit is not run (not installed / unsupported on Windows in this environment); no real-device run.")
    text = "\n".join(lines) + "\n"
    (EVIDENCE / "cross-browser.txt").write_text(text, encoding="utf-8", newline="\n")
    print(text)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
