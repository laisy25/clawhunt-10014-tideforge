"""Pytest fixtures: static HTTP server for the reference solution + headless Chromium."""
from __future__ import annotations

import functools
import http.server
import json
import socket
import socketserver
import threading
from pathlib import Path

import pytest
from playwright.sync_api import sync_playwright

SOLUTION_ROOT = Path(__file__).resolve().parents[1]
ROOT = SOLUTION_ROOT.parent
DATA = json.loads((ROOT / "materials" / "data" / "game.json").read_text(encoding="utf-8"))
TOKENS = json.loads((ROOT / "materials" / "design" / "tokens.json").read_text(encoding="utf-8"))


def _free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


class _QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):  # noqa: D401 - silence access log
        pass


@pytest.fixture(scope="session")
def static_server():
    port = _free_port()
    handler = functools.partial(_QuietHandler, directory=str(SOLUTION_ROOT))
    httpd = socketserver.ThreadingTCPServer(("127.0.0.1", port), handler)
    httpd.daemon_threads = True
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{port}"
    httpd.shutdown()
    httpd.server_close()


@pytest.fixture(scope="session")
def browser():
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        yield browser
        browser.close()


@pytest.fixture
def open_page(browser, static_server):
    contexts = []

    def _open(seed=20261222, test=True, viewport=(1280, 720), mobile=False, best=None,
              data_override=None, path="/index.html"):
        ctx = browser.new_context(
            viewport={"width": viewport[0], "height": viewport[1]},
            device_scale_factor=1,
            has_touch=mobile,
            is_mobile=mobile,
        )
        contexts.append(ctx)
        if best is not None:
            ctx.add_init_script(
                "try { window.localStorage.setItem('tideforge.best', '%d'); } catch (e) {}" % int(best)
            )
        if data_override is not None:
            body = json.dumps(data_override)
            ctx.route(
                "**/data/game.json",
                lambda route: route.fulfill(status=200, content_type="application/json", body=body),
            )
        page = ctx.new_page()
        errors = []
        page.on("pageerror", lambda err: errors.append("pageerror: " + str(err)))
        page.on(
            "console",
            lambda msg: errors.append("console.error: " + msg.text) if msg.type == "error" else None,
        )
        suffix = "&test=1" if test else ""
        page.goto(f"{static_server}{path}?seed={seed}{suffix}", wait_until="load")
        page.wait_for_function("() => window.__TIDEFORGE__ && window.__TIDEFORGE_READY__", timeout=15000)
        return page, errors

    yield _open
    for ctx in contexts:
        try:
            ctx.close()
        except Exception:
            pass
