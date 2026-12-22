#!/usr/bin/env python3
"""Independent verifier for TIDEFORGE (ClawHunt #10014).

Usage:
    python verifier/run_verifier.py --submission solution --out evidence/verifier-reference.json
    python verifier/run_verifier.py --submission /path/to/game --out result.json

30 weighted checks (100 points), 7 gates. It drives the submission in headless
Chromium, checks rules on snapshots, samples real pixels, cross-checks the
deterministic engine against the independent Python oracle (verifier/oracle.py)
tick by tick on 18 scenarios + the reference plan, swaps data/game.json for a
custom config and replays it, and compares against the reference images.

Package-level checks (A1, S1) inspect the task package that contains this
verifier; game checks inspect --submission (default: solution/).
"""
from __future__ import annotations

import argparse
import colorsys
import functools
import hashlib
import http.server
import io
import json
import shutil
import socket
import socketserver
import subprocess
import sys
import tempfile
import threading
import time
import traceback
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))

import scenarios as scn  # noqa: E402
from oracle import Oracle  # noqa: E402

DEFAULT_CONFIG = json.loads((HERE / "data" / "game.json").read_text(encoding="utf-8"))
CUSTOM_CONFIG = json.loads((HERE / "custom_data" / "game.json").read_text(encoding="utf-8"))
TOKENS = json.loads((HERE / "data" / "tokens.json").read_text(encoding="utf-8"))
REF_DIR = ROOT / "materials" / "reference"
SEED = 20261222

# ───────────────────────── check table ─────────────────────────
CHECKS = [
    # id, label, group, weight, gate
    ("A1", "交付文件与四部分齐全", "S", 4, True),
    ("A2", "干净启动：零外网 / 零报错 / READY", "F", 4, True),
    ("A3", "testid 与 DOM 契约", "F", 3, True),
    ("B1", "数据驱动与换数据重跑", "Q", 4, False),
    ("B2", "潮汐双路径与潮汐台淹没规则", "F", 5, True),
    ("B3", "建造 / 升级 / 出售 / 策略经济", "F", 4, False),
    ("B4", "目标策略四态", "F", 3, False),
    ("B5", "伤害 / 护甲 / 暴击 / 减速 / 免疫", "F", 5, True),
    ("B6", "溅射与连锁规则", "F", 3, False),
    ("B7", "波次 / 整备 / 提前开波 / 清波 / 胜负", "F", 4, False),
    ("B8", "确定性：同 seed 同操作同状态", "Q", 3, False),
    ("B9", "best 持久化", "F", 2, False),
    ("B10", "参考打法可通关（提前开波 / 等待）", "Q", 4, False),
    ("B11", "独立 oracle 逐 tick 对拍", "Q", 7, True),
    ("B12", "空守必败 / 只守低潮必败", "Q", 2, False),
    ("C1", "HUD 文本与遮罩四态", "F", 3, False),
    ("C2", "按钮 / 键盘 / 点击交互", "F", 3, False),
    ("C3", "塔栏 / 信息面板 / 策略禁用 / 满级", "F", 3, False),
    ("C4", "toast 与音效开关", "F", 2, False),
    ("D1", "桌面 1280×720 布局", "V", 2, False),
    ("D2", "移动端 390×844 布局与点按建造", "V", 3, False),
    ("D3", "tokens 生效", "V", 2, False),
    ("D4", "文本对比度 WCAG AA", "V", 2, False),
    ("D5", "零外部资源 / 零第三方素材", "V", 3, False),
    ("E1", "画布配色：背景 / 路径 / 潮汐台", "V", 4, True),
    ("E2", "塔与敌人配色", "V", 3, False),
    ("E3", "淹没塔变暗", "V", 2, False),
    ("E4", "选中射程环", "V", 2, False),
    ("E5", "参考图可复现", "V", 3, False),
    ("S1", "来源授权 / 去重 / 题目完整性", "S", 6, False),
]

REQUIRED_TESTIDS = [
    "app", "hud", "hud-wave", "hud-tide", "hud-prep", "hud-gold", "hud-lives",
    "hud-score", "hud-best", "hud-kills", "hud-seed", "stage", "board", "overlay",
    "overlay-title", "overlay-detail", "toast", "sidebar", "tower-bar",
    "tower-btn-bolt", "tower-btn-frost", "tower-btn-mortar", "tower-btn-arc",
    "tower-info", "tower-info-name", "tower-info-level", "tower-info-stats",
    "btn-upgrade", "btn-sell", "btn-policy", "btn-start", "btn-pause", "btn-call",
    "btn-restart", "btn-sound", "legend",
]

PACKAGE_FILES = [
    "task/TASK.md", "task/feedback/round-1.md", "task/feedback/round-2.md", "task/feedback/round-3.md",
    "materials/data/game.json", "materials/design/tokens.json", "materials/design/VISUAL_SPEC.md",
    "materials/reference/ref-01-idle.png", "materials/reference/ref-02-lowtide.png",
    "materials/reference/ref-03-hightide.png", "materials/reference/ref-04-victory.png",
    "materials/reference/ref-05-mobile.png", "materials/README.md", "materials/SHA256SUMS",
    "solution/index.html", "solution/styles.css", "solution/src/engine.js", "solution/src/render.js",
    "solution/src/main.js", "solution/src/sound.js", "solution/data/game.json",
    "solution/design/tokens.json", "solution/README.md", "solution/tests/conftest.py",
    "docs/RUBRIC.md", "docs/BLOCKING_CRITERIA.md", "docs/SOURCES_AND_LICENSES.md",
    "docs/DESIGN_NOTES.md", "verifier/oracle.py", "verifier/run_verifier.py",
    "verifier/scenarios.py", "verifier/mutants/apply_mutants.py",
    "verifier/cross_browser_smoke.py", "identify.py", "README.md", "LICENSE", "LICENSE-DOCS.md",
]

# ───────────────────────── small helpers ─────────────────────────
def expect(cond, msg):
    if not cond:
        raise AssertionError(msg)


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


class StaticServer:
    def __init__(self, directory: Path):
        self.port = free_port()
        handler = functools.partial(Quiet, directory=str(directory))
        self.httpd = socketserver.ThreadingTCPServer(("127.0.0.1", self.port), handler)
        self.httpd.daemon_threads = True
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()

    @property
    def base(self):
        return f"http://127.0.0.1:{self.port}"

    def stop(self):
        try:
            self.httpd.shutdown()
            self.httpd.server_close()
        except Exception:
            pass


def hsv(rgb):
    r, g, b = [c / 255.0 for c in rgb]
    h, s, v = colorsys.rgb_to_hsv(r, g, b)
    return round(h * 360.0, 1), round(s, 2), round(v, 2)


def hex_rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def luminance(rgb):
    def lin(c):
        c = c / 255.0
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    r, g, b = rgb
    return 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b)


def contrast(a, b):
    la, lb = luminance(a), luminance(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


def hue_ok(rgb, h_lo, h_hi, s_min, v_min):
    h, s, v = hsv(rgb)
    return s >= s_min and v >= v_min and h_lo <= h <= h_hi


def hue_msg(name, rgb, h_lo, h_hi, s_min, v_min):
    return f"{name}: rgb={rgb} hsv={hsv(rgb)} (期望 hue∈[{h_lo},{h_hi}] S≥{s_min} V≥{v_min})"


def pixels(img):
    fn = getattr(img, "get_flattened_data", None)
    return list(fn()) if fn else list(img.getdata())


def compare_snaps(a, b, path="", tol=1e-6):
    diffs = []
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b)):
            if k == "best":
                continue
            if k not in a or k not in b:
                diffs.append(f"{path}.{k}: missing")
            else:
                diffs += compare_snaps(a[k], b[k], f"{path}.{k}", tol)
    elif isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            diffs.append(f"{path}: len {len(a)} vs {len(b)}")
        for i, (x, y) in enumerate(zip(a, b)):
            diffs += compare_snaps(x, y, f"{path}[{i}]", tol)
    elif isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool) and not isinstance(b, bool):
        if abs(a - b) > tol:
            diffs.append(f"{path}: {a} vs {b}")
    elif a != b:
        diffs.append(f"{path}: {a!r} vs {b!r}")
    return diffs


def run_hidden(args, cwd=None, timeout=120):
    kwargs = {"cwd": str(cwd) if cwd else None, "capture_output": True, "text": True,
              "encoding": "utf-8", "errors": "replace", "timeout": timeout}
    if sys.platform == "win32":
        si = subprocess.STARTUPINFO()
        si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        si.wShowWindow = 0
        kwargs["creationflags"] = 0x00000200 | 0x08000000
        kwargs["startupinfo"] = si
    return subprocess.run([str(a) for a in args], **kwargs)


# ───────────────────────── visual scenarios ─────────────────────────
VIS_LOW = {
    "wave": 1, "phase": "wave", "tide": "low", "tick": 0, "waveStartTick": 999,
    "gold": 300, "lives": 20, "score": 0,
    "towers": [
        {"plot": 0, "type": "bolt", "level": 1, "cooldown": 50},
        {"plot": 1, "type": "frost", "level": 1, "cooldown": 50},
        {"plot": 5, "type": "mortar", "level": 1, "cooldown": 50},
        {"plot": 7, "type": "arc", "level": 1, "cooldown": 50},
    ],
    "enemies": [
        {"id": 1, "type": "crawler", "dist": 300},
        {"id": 2, "type": "runner", "dist": 600},
        {"id": 3, "type": "brute", "dist": 900},
        {"id": 4, "type": "shell", "dist": 1100},
        {"id": 5, "type": "wisp", "dist": 1300},
    ],
}

VIS_HIGH_TOWERS = [
    {"plot": 0, "type": "bolt", "level": 2, "cooldown": 50},
    {"plot": 1, "type": "bolt", "level": 2, "cooldown": 50},
    {"plot": 12, "type": "frost", "level": 1, "cooldown": 50},
    {"plot": 13, "type": "arc", "level": 2, "cooldown": 50},
    {"plot": 15, "type": "mortar", "level": 1, "cooldown": 50},
    {"plot": 16, "type": "arc", "level": 1, "cooldown": 50},
    {"plot": 18, "type": "bolt", "level": 2, "cooldown": 50},
    {"plot": 19, "type": "mortar", "level": 2, "cooldown": 50},
]
VIS_HIGH = {
    "wave": 4, "phase": "wave", "tide": "high", "tick": 0, "waveStartTick": 999,
    "gold": 300, "lives": 20, "score": 0, "towers": VIS_HIGH_TOWERS, "enemies": [],
}
VIS_HIGH_EMPTY = {
    "wave": 1, "phase": "wave", "tide": "low", "tick": 0, "waveStartTick": 999,
    "gold": 300, "lives": 20, "score": 0, "towers": VIS_HIGH_TOWERS, "enemies": [],
}

# reference-render scenarios (mirror materials/render_reference.py)
REF_LOW = {
    "wave": 3, "phase": "wave", "tide": "low", "tick": 200, "waveStartTick": 500,
    "gold": 118, "lives": 18, "score": 312, "kills": 22, "leaked": 2, "selectedPlot": 5,
    "towers": [
        {"plot": 0, "type": "bolt", "level": 2}, {"plot": 1, "type": "bolt", "level": 2},
        {"plot": 4, "type": "frost", "level": 1}, {"plot": 5, "type": "mortar", "level": 1, "cooldown": 0},
        {"plot": 7, "type": "arc", "level": 1, "cooldown": 5}, {"plot": 13, "type": "arc", "level": 1, "cooldown": 2},
        {"plot": 18, "type": "bolt", "level": 1, "cooldown": 0},
    ],
    "enemies": [
        {"id": 1, "type": "brute", "dist": 280, "hp": 118}, {"id": 2, "type": "crawler", "dist": 430, "hp": 38},
        {"id": 3, "type": "crawler", "dist": 560, "hp": 52}, {"id": 4, "type": "wisp", "dist": 720, "hp": 66},
        {"id": 5, "type": "crawler", "dist": 840, "hp": 24}, {"id": 6, "type": "brute", "dist": 960, "hp": 150},
        {"id": 7, "type": "wisp", "dist": 1050, "hp": 40}, {"id": 8, "type": "crawler", "dist": 1150, "hp": 60},
        {"id": 9, "type": "crawler", "dist": 1290, "hp": 44},
    ],
}
REF_HIGH = {
    "wave": 4, "phase": "wave", "tide": "high", "tick": 320, "waveStartTick": 900,
    "gold": 92, "lives": 17, "score": 486, "kills": 30, "leaked": 3, "selectedPlot": 13,
    "towers": [
        {"plot": 0, "type": "bolt", "level": 2}, {"plot": 1, "type": "bolt", "level": 2},
        {"plot": 12, "type": "frost", "level": 1}, {"plot": 13, "type": "arc", "level": 2, "cooldown": 0},
        {"plot": 15, "type": "mortar", "level": 1, "cooldown": 0}, {"plot": 16, "type": "arc", "level": 1, "cooldown": 0},
        {"plot": 18, "type": "bolt", "level": 2, "cooldown": 0}, {"plot": 19, "type": "mortar", "level": 2, "cooldown": 0},
    ],
    "enemies": [
        {"id": 1, "type": "runner", "dist": 160, "hp": 42}, {"id": 2, "type": "runner", "dist": 300, "hp": 20},
        {"id": 3, "type": "shell", "dist": 450, "hp": 116}, {"id": 4, "type": "runner", "dist": 520, "hp": 30},
        {"id": 5, "type": "shell", "dist": 640, "hp": 80}, {"id": 6, "type": "wisp", "dist": 760, "hp": 60},
        {"id": 7, "type": "wisp", "dist": 880, "hp": 84}, {"id": 8, "type": "shell", "dist": 980, "hp": 100},
        {"id": 9, "type": "wisp", "dist": 1080, "hp": 40}, {"id": 10, "type": "runner", "dist": 1140, "hp": 42},
    ],
}


# ───────────────────────── verifier ─────────────────────────
class Verifier:
    def __init__(self, submission: Path, out: Path):
        self.submission = submission.resolve()
        self.out = out
        self.sessions = []
        self.results = {}
        self.servers = []
        self.browser = None
        self.pw = None
        self.tempdir = None

    # ── session helpers ──
    def server(self, directory: Path):
        srv = StaticServer(directory)
        self.servers.append(srv)
        return srv

    def session(self, base, seed=SEED, test=True, viewport=(1280, 720), mobile=False, best=None):
        ctx = self.browser.new_context(
            viewport={"width": viewport[0], "height": viewport[1]},
            device_scale_factor=1, has_touch=mobile, is_mobile=mobile,
        )
        if best is not None:
            ctx.add_init_script("try { window.localStorage.setItem('tideforge.best', '%d'); } catch (e) {}" % int(best))
        page = ctx.new_page()
        sess = {"ctx": ctx, "page": page, "errors": [], "requests": []}
        page.on("pageerror", lambda err: sess["errors"].append("pageerror: " + str(err)))
        page.on("console", lambda m: sess["errors"].append("console.error: " + m.text) if m.type == "error" else None)
        page.on("request", lambda r: sess["requests"].append(r.url))
        suffix = "&test=1" if test else ""
        page.goto(f"{base}/index.html?seed={seed}{suffix}", wait_until="load")
        page.wait_for_function("() => window.__TIDEFORGE__ && window.__TIDEFORGE_READY__", timeout=20000)
        self.sessions.append(sess)
        return sess

    def close_session(self, sess):
        try:
            sess["ctx"].close()
        except Exception:
            pass
        if sess in self.sessions:
            self.sessions.remove(sess)

    def close_all(self):
        for s in list(self.sessions):
            self.close_session(s)
        for srv in self.servers:
            srv.stop()
        if self.browser:
            try:
                self.browser.close()
            except Exception:
                pass
        if self.pw:
            try:
                self.pw.stop()
            except Exception:
                pass
        if self.tempdir:
            shutil.rmtree(self.tempdir, ignore_errors=True)

    # ── page primitives ──
    @staticmethod
    def snap(page):
        return page.evaluate("() => window.__TIDEFORGE__.snapshot()")

    @staticmethod
    def load(page, scenario):
        return page.evaluate("(sc) => window.__TIDEFORGE__.loadScenario(sc)", scenario)

    @staticmethod
    def step(page, n=1):
        return page.evaluate("(n) => window.__TIDEFORGE__.stepTicks(n)", n)

    @staticmethod
    def call(page, method, *args):
        return page.evaluate("([m, a]) => window.__TIDEFORGE__[m](...a)", [method, list(args)])

    @staticmethod
    def text(page, testid):
        return page.locator(f'[data-testid="{testid}"]').inner_text().strip()

    @staticmethod
    def board_rect(page):
        return page.evaluate(
            "() => { const r = document.querySelector('[data-testid=\"board\"]').getBoundingClientRect();"
            " return { left: r.left, top: r.top, width: r.width, height: r.height }; }"
        )

    @staticmethod
    def shot(page):
        return Image.open(io.BytesIO(page.screenshot())).convert("RGB")

    def click_plot(self, page, plot):
        pt = page.evaluate("(i) => window.__TIDEFORGE__.plotClientPoint(i)", plot)
        page.mouse.click(pt["x"], pt["y"])

    @staticmethod
    def pixel(img, rect, lx, ly):
        sx = rect["left"] + lx * rect["width"] / 960.0
        sy = rect["top"] + ly * rect["height"] / 540.0
        return img.getpixel((int(round(sx)), int(round(sy))))

    def base(self):
        return self._base

    # ── generic scenario helpers ──
    def open_default(self, **kw):
        return self.session(self._base, **kw)

    def load_and_step(self, sess, scenario, ticks=1):
        self.load(sess["page"], scenario)
        self.step(sess["page"], ticks)
        return self.snap(sess["page"])

    def replay_browser(self, page, entry, data):
        scenario = dict(entry["sc"])
        scenario.setdefault("seed", data["defaultSeed"])
        self.load(page, scenario)
        actions = sorted(entry.get("actions") or [], key=lambda a: a.get("at", 0))
        ai = 0
        snaps = []
        for _ in range(entry["ticks"]):
            tick = self.snap(page)["tick"]
            while ai < len(actions) and actions[ai].get("at", 0) <= tick:
                act = actions[ai]
                self.call(page, act["method"], *act.get("args", []))
                ai += 1
            self.step(page, 1)
            snaps.append(self.snap(page))
        return snaps

    def run_bot(self, page, plan, call_early=True):
        costs = {t: [lv["cost"] for lv in d["levels"]] for t, d in DEFAULT_CONFIG["towers"].items()}
        return page.evaluate(scn.BOT_JS, [plan, costs, call_early])

    # ── run ──
    def run(self):
        self.pw = sync_playwright().start()
        self.browser = self.pw.chromium.launch(headless=True)
        self._base = self.server(self.submission).base
        self.custom_base = None
        for cid, label, group, weight, gate in CHECKS:
            t0 = time.time()
            fn = getattr(self, "check_" + cid, None)
            try:
                if fn is None:
                    raise AssertionError("check not implemented")
                detail = fn()
                self.results[cid] = {"id": cid, "label": label, "group": group, "weight": weight,
                                     "gate": gate, "pass": True, "detail": detail or "ok",
                                     "seconds": round(time.time() - t0, 2)}
            except Exception as exc:  # noqa: BLE001
                detail = str(exc).strip().splitlines()[0][:400] if str(exc).strip() else exc.__class__.__name__
                self.results[cid] = {"id": cid, "label": label, "group": group, "weight": weight,
                                     "gate": gate, "pass": False, "detail": detail,
                                     "seconds": round(time.time() - t0, 2)}
            r = self.results[cid]
            print(f"{'PASS' if r['pass'] else 'FAIL'} {cid:4s} {weight:2d}  {label}  — {r['detail'][:120]}", flush=True)
        return self.report()

    def report(self):
        checks = [self.results[c[0]] for c in CHECKS if c[0] in self.results]
        score = sum(c["weight"] for c in checks if c["pass"])
        failed = [c["id"] for c in checks if not c["pass"]]
        gates = [c["id"] for c in checks if c["gate"] and not c["pass"]]
        if not checks:
            status = "gate_failed"
        elif gates:
            status = "gate_failed"
        elif failed:
            status = "partial"
        else:
            status = "resolved"
        groups = {}
        for g in ("V", "F", "Q", "S"):
            gs = [c for c in checks if c["group"] == g]
            groups[g] = {"score": sum(c["weight"] for c in gs if c["pass"]),
                         "max": sum(c["weight"] for c in gs), "checks": len(gs),
                         "passed": sum(1 for c in gs if c["pass"])}
        rep = {
            "task": 10014, "package": "TIDEFORGE", "submission": str(self.submission),
            "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "score": score, "max": sum(c["weight"] for c in checks),
            "status": status, "gate_failed": gates, "failed_checks": failed,
            "groups": groups, "checks": checks,
        }
        self.out.parent.mkdir(parents=True, exist_ok=True)
        self.out.write_text(json.dumps(rep, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"\n== score {score}/100 · status={status} · gates failed={gates or 'none'} · failed={failed or 'none'}")
        return rep

    # ═════════════════════ A · package / boot ═════════════════════
    def check_A1(self):
        missing = [f for f in PACKAGE_FILES if not (ROOT / f).exists()]
        expect(not missing, f"缺文件: {missing[:8]}")
        expect((ROOT / "materials/reference/ref-05-mobile.png").stat().st_size > 50000, "ref-05-mobile.png 过小")
        return f"{len(PACKAGE_FILES)} 个四部分文件齐全（task/feedback 3 轮、materials 5 图+数据+token、solution、docs、verifier）"

    def check_A2(self):
        sess = self.open_default()
        page = sess["page"]
        s = self.snap(page)
        expect(not sess["errors"], f"启动报错: {sess['errors'][:3]}")
        ext = [u for u in sess["requests"] if not u.startswith(self._base) and not u.startswith("data:")]
        expect(not ext, f"外网请求: {ext[:3]}")
        expect(page.evaluate("() => window.__TIDEFORGE__.error") in (None, ""), "window.__TIDEFORGE__.error 非空")
        expect(s["status"] == "idle" and s["phase"] == "prep", f"初态不对: {s['status']}/{s['phase']}")
        expect(s["gold"] == 260 and s["lives"] == 20 and s["wave"] == 1 and s["totalWaves"] == 6, "初值不对")
        expect(self.text(page, "overlay-title") == "READY" and page.locator('[data-testid="overlay"]').is_visible(), "READY 遮罩不可见")
        expect(page.locator('[data-testid="hud-gold"]').inner_text() == "260", "HUD 金币初值不对")
        self.close_session(sess)
        return f"零外网零报错；READY；idle/gold=260/lives=20/wave=1/6；资源 {len(sess['requests'])} 个均同源"

    def check_A3(self):
        sess = self.open_default()
        page = sess["page"]
        for tid in REQUIRED_TESTIDS:
            expect(page.locator(f'[data-testid="{tid}"]').count() == 1, f"testid 缺失或重复: {tid}")
        info = page.evaluate("() => { const c = document.querySelector('[data-testid=\"board\"]'); return c.tagName + ':' + c.width + 'x' + c.height; }")
        expect(info == "CANVAS:960x540", f"board 不是 960×540 canvas: {info}")
        expect(page.locator('[data-testid="toast"]').is_hidden(), "toast 初始应隐藏")
        self.call(page, "start")
        expect(page.locator('[data-testid="overlay"]').is_hidden(), "running 时 overlay 应隐藏")
        self.close_session(sess)
        return f"{len(REQUIRED_TESTIDS)} 个 testid 齐全；board=CANVAS 960×540；overlay/toast 行为正确"

    # ═════════════════════ B · rules ═════════════════════
    def check_B1(self):
        # copy submission to a temp dir, swap data/game.json with the custom config
        tmp = Path(tempfile.mkdtemp(prefix="tf-custom-"))
        self.tempdir = tmp
        game = tmp / "game"
        shutil.copytree(self.submission, game)
        (game / "data").mkdir(exist_ok=True)
        (game / "data" / "game.json").write_text(json.dumps(CUSTOM_CONFIG, ensure_ascii=False, indent=2), encoding="utf-8")
        srv = self.server(game)
        sess = self.session(srv.base)
        page = sess["page"]
        s = self.snap(page)
        expect(s["gold"] == 333 and s["lives"] == 9 and s["totalWaves"] == 2, f"custom 初值未跟随: gold={s['gold']} lives={s['lives']} waves={s['totalWaves']}")
        expect(self.text(page, "hud-gold") == "333" and self.text(page, "hud-lives") == "9", "HUD 未跟随 custom 数据")
        expect(self.text(page, "hud-wave") == "1/2", "hud-wave 未跟随 2 波")
        expect(page.locator('[data-testid="tower-btn-bolt"] .tb-cost').inner_text() == "$45", "弩炮造价未跟随 $45")
        self.call(page, "start")
        plan = [
            ["build", 0, "bolt"], ["build", 1, "bolt"], ["build", 13, "arc"],
            ["build", 18, "bolt"], ["build", 19, "mortar"], ["upgrade", 18], ["upgrade", 13], ["upgrade", 19],
        ]
        costs = {t: [lv["cost"] for lv in d["levels"]] for t, d in CUSTOM_CONFIG["towers"].items()}
        out = page.evaluate(scn.BOT_JS, [plan, costs, True])
        fin = out["final"]
        expect(fin["status"] == "victory" and fin["wave"] == 2 and fin["totalWaves"] == 2, f"custom 通关失败: {fin['status']} wave={fin['wave']}")
        expect(fin["kills"] + fin["leaked"] == 17 and fin["leaked"] == 0, f"custom 敌人数量/血量未跟随: kills={fin['kills']} leaked={fin['leaked']}")
        expect(fin["score"] == 233 and fin["gold"] == 81 and fin["lives"] == 9, f"custom 经济未跟随: score={fin['score']} gold={fin['gold']} lives={fin['lives']}")
        self.close_session(sess)
        return "换 custom_data：gold=333/lives=9/2 波/弩炮 $45/爬虫 30 血 → 通关 score=233 gold=81 lives=9"

    def check_B2(self):
        sess = self.open_default()
        page = sess["page"]
        self.call(page, "start")
        # path lengths: high 22 tiles (1320px) -> crawler leaks at tick 60; low 30 tiles -> tick 82
        self.load(page, {"wave": 2, "phase": "wave", "tide": "high", "tick": 0, "waveStartTick": 999, "enemies": [{"id": 1, "type": "crawler", "dist": 0}]})
        self.step(page, 59)
        s = self.snap(page)
        expect(s["lives"] == 20 and len(s["enemies"]) == 1 and abs(s["enemies"][0]["dist"] - 1298) < 1e-6, "high 路径前 59 tick 不对")
        self.step(page, 1)
        s = self.snap(page)
        expect(s["lives"] == 19 and s["leaked"] == 1 and not s["enemies"], "high 路径应在第 60 tick 漏怪")
        self.load(page, {"wave": 1, "phase": "wave", "tide": "low", "tick": 0, "waveStartTick": 999, "enemies": [{"id": 1, "type": "crawler", "dist": 0}]})
        self.step(page, 81)
        s = self.snap(page)
        expect(s["lives"] == 20 and len(s["enemies"]) == 1 and abs(s["enemies"][0]["dist"] - 1782) < 1e-6, "low 路径前 81 tick 不对")
        self.step(page, 1)
        expect(self.snap(page)["lives"] == 19 and self.snap(page)["leaked"] == 1, "low 路径应在第 82 tick 漏怪")
        # high tide: tide plots cannot be built on; submerged tower frozen & silent
        self.load(page, {"wave": 2, "phase": "prep", "tide": "high", "tick": 0, "prepTicks": 20, "gold": 500})
        expect(self.call(page, "build", 14, "bolt") is False, "高潮潮汐台 14 仍可建造")
        expect(self.call(page, "build", 15, "mortar") is False, "高潮潮汐台 15 仍可建造")
        expect(self.call(page, "build", 13, "arc") is True, "高潮非潮汐台 13 应可建造")
        self.load(page, {"wave": 2, "phase": "wave", "tide": "high", "tick": 0, "waveStartTick": 999,
                         "towers": [{"plot": 15, "type": "arc", "level": 1, "cooldown": 0}, {"plot": 13, "type": "arc", "level": 1, "cooldown": 0}],
                         "enemies": [{"id": 1, "type": "wisp", "dist": 900, "hp": 80}]})
        s = self.snap(page)
        tw = {t["plot"]: t for t in s["towers"]}
        expect(tw[15]["submerged"] is True and tw[13]["submerged"] is False, "submerged 标记不对")
        expect(s["plots"][15]["submerged"] is True and s["plots"][15]["tidePlot"] is True, "plots[15] 淹没标记不对")
        self.step(page, 1)
        s = self.snap(page)
        expect(s["enemies"][0]["hp"] == 80, "淹没塔 15 不应开火")
        tw = {t["plot"]: t for t in s["towers"]}
        expect(tw[15]["cooldown"] == 0, "淹没塔冷却应冻结")
        # low tide: same tower fires
        self.load(page, {"wave": 2, "phase": "wave", "tide": "low", "tick": 0, "waveStartTick": 999,
                         "towers": [{"plot": 15, "type": "arc", "level": 1, "cooldown": 0}, {"plot": 13, "type": "arc", "level": 1, "cooldown": 0}],
                         "enemies": [{"id": 1, "type": "wisp", "dist": 1200, "hp": 80}]})
        self.step(page, 1)
        s = self.snap(page)
        expect(s["enemies"][0]["hp"] == 24, f"低潮潮汐台应开火: hp={s['enemies'][0]['hp']}")
        expect({t["plot"]: t for t in s["towers"]}[15]["cooldown"] == 14, "低潮潮汐台冷却未启动")
        # wave clear switches tide to next wave (high) + prep 40
        self.load(page, {"wave": 1, "phase": "wave", "tide": "low", "tick": 0, "waveStartTick": 1, "lives": 20, "gold": 260, "score": 0})
        self.step(page, 152)
        s = self.snap(page)
        expect(s["wave"] == 2 and s["phase"] == "prep" and s["tide"] == "high" and s["prepTicks"] == 40, f"清波后未切高潮整备: {s['wave']}/{s['phase']}/{s['tide']}/{s['prepTicks']}")
        expect(s["gold"] == 290 and s["score"] == 30 and s["lives"] == 12 and s["leaked"] == 8, "清波奖励/漏怪不对")
        self.close_session(sess)
        return "高 22 格/低 30 格漏怪 tick 精确；高潮潮汐台禁建+停火+冷却冻结；清波切高潮+40 tick 整备"

    def check_B3(self):
        sess = self.open_default()
        page = sess["page"]
        self.call(page, "start")
        self.load(page, {"wave": 1, "phase": "prep", "tide": "low", "tick": 0, "prepTicks": 30, "gold": 500})
        costs = {t: d["levels"][0]["cost"] for t, d in DEFAULT_CONFIG["towers"].items()}
        gold = 500
        for plot, t in enumerate(["bolt", "frost", "mortar", "arc"]):
            expect(self.call(page, "build", plot, t) is True, f"build {t} 失败")
            gold -= costs[t]
            expect(self.snap(page)["gold"] == gold, f"{t} 造价未按数据扣除")
        expect(self.call(page, "build", 0, "bolt") is False, "已占用塔位仍可建造")
        expect(self.call(page, "build", 1, "laser") is False, "非法塔类型被接受")
        expect(self.call(page, "build", 99, "bolt") is False, "非法塔位被接受")
        self.load(page, {"wave": 1, "phase": "prep", "tide": "low", "tick": 0, "prepTicks": 30, "gold": 100})
        expect(self.call(page, "build", 0, "bolt") is True, "100 金应能造弩炮")
        expect(self.call(page, "build", 1, "mortar") is False, "金币不足仍可建造")
        expect(self.snap(page)["gold"] == 40, "金币不足后余额不对")
        self.load(page, {"wave": 1, "phase": "prep", "tide": "low", "tick": 0, "prepTicks": 30, "gold": 500})
        expect(self.call(page, "build", 0, "bolt") is True, "build 失败")
        expect(self.call(page, "upgrade", 0) is True and self.snap(page)["gold"] == 390, "L1→L2 升级/扣费不对")
        expect(self.call(page, "upgrade", 0) is True and self.snap(page)["gold"] == 310, "L2→L3 升级/扣费不对")
        t = self.snap(page)["towers"][0]
        expect(t["level"] == 3 and t["invested"] == 190, f"L3/invested 不对: {t}")
        expect(self.call(page, "upgrade", 0) is False and self.snap(page)["gold"] == 310, "满级仍可升级")
        refund = self.call(page, "sell", 0)
        expect(refund == 133 and self.snap(page)["gold"] == 443, f"出售返还不对: refund={refund} gold={self.snap(page)['gold']}")
        expect(self.call(page, "sell", 0) == 0, "空塔位出售应返回 0")
        self.call(page, "setPaused", True)
        expect(self.call(page, "build", 1, "bolt") is False and self.call(page, "upgrade", 1) is False, "暂停时仍可操作")
        self.close_session(sess)
        return "四塔造价/升级/满级/出售 70% 返还/非法与暂停拒绝均符合数据"

    def check_B4(self):
        sess = self.open_default()
        page = sess["page"]
        self.call(page, "start")
        enemies = [{"id": 1, "type": "runner", "dist": 60, "hp": 20}, {"id": 2, "type": "brute", "dist": 190, "hp": 170}]
        out = {}
        for pol in ("first", "last", "strongest", "weakest"):
            self.load(page, {"wave": 1, "phase": "wave", "tide": "low", "tick": 0, "waveStartTick": 999,
                             "towers": [{"plot": 0, "type": "bolt", "level": 1, "cooldown": 0, "policy": pol}],
                             "enemies": enemies})
            self.step(page, 1)
            out[pol] = {e["id"]: e for e in self.snap(page)["enemies"]}
        expect(out["first"][2]["hp"] < 170 and out["first"][1]["hp"] == 20, "first 应打最远的甲壳兽")
        expect(out["strongest"][2]["hp"] < 170 and out["strongest"][1]["hp"] == 20, "strongest 应打血最多的甲壳兽")
        expect(1 not in out["last"] and out["last"][2]["hp"] == 170, "last 应打最近的游鱼")
        expect(1 not in out["weakest"] and out["weakest"][2]["hp"] == 170, "weakest 应打血最少的游鱼")
        # frost ignores policy
        self.load(page, {"wave": 1, "phase": "prep", "tide": "low", "tick": 0, "prepTicks": 20, "gold": 500})
        self.call(page, "build", 4, "frost")
        expect(self.call(page, "setPolicy", 4, "last") is False, "霜塔不应接受目标策略")
        expect(self.call(page, "cyclePolicy", 4) is None, "霜塔 cyclePolicy 应返回 null")
        self.close_session(sess)
        return "first/last/strongest/weakest 四态选目标正确（含并列取小 id）；霜塔拒绝策略"

    def check_B5(self):
        sess = self.open_default()
        page = sess["page"]
        self.call(page, "start")
        # armor floor: frost 6 vs shell armor 10 -> 1; arc 30 vs 10 -> 20; mortar 40 vs 10 -> 30
        self.load(page, {"wave": 1, "phase": "wave", "tide": "low", "tick": 0, "waveStartTick": 999,
                         "towers": [{"plot": 4, "type": "frost", "level": 1, "cooldown": 0},
                                    {"plot": 0, "type": "arc", "level": 1, "cooldown": 0},
                                    {"plot": 18, "type": "mortar", "level": 1, "cooldown": 0}],
                         "enemies": [{"id": 1, "type": "shell", "dist": 560, "hp": 110},
                                     {"id": 2, "type": "shell", "dist": 60, "hp": 110},
                                     {"id": 3, "type": "shell", "dist": 1700, "hp": 110}]})
        self.step(page, 1)
        e = {x["id"]: x for x in self.snap(page)["enemies"]}
        expect(e[1]["hp"] == 109, f"霜塔 6 vs 甲 10 应扣 1: hp={e[1]['hp']}")
        expect(e[2]["hp"] == 90, f"链雷 30 vs 甲 10 应扣 20: hp={e[2]['hp']}")
        expect(e[3]["hp"] == 80, f"轰炉 40 vs 甲 10 应扣 30: hp={e[3]['hp']}")
        # crit rate over 100 seeds + same-seed repeatability
        crits = 0
        for seed in range(1, 101):
            self.load(page, {"seed": seed, "wave": 1, "phase": "wave", "tide": "low", "tick": 0, "waveStartTick": 999,
                             "towers": [{"plot": 0, "type": "bolt", "level": 1, "cooldown": 0}],
                             "enemies": [{"id": 1, "type": "boss", "dist": 60, "hp": 500, "maxHp": 500}]})
            self.step(page, 1)
            hp = self.snap(page)["enemies"][0]["hp"]
            expect(hp in (484, 462), f"暴击伤害不对: seed={seed} hp={hp}")
            crits += 1 if hp == 462 else 0
        expect(10 <= crits <= 32, f"100 seed 暴击数异常: {crits}")
        outcomes = []
        for _ in range(2):
            self.load(page, {"seed": 777, "wave": 1, "phase": "wave", "tide": "low", "tick": 0, "waveStartTick": 999,
                             "towers": [{"plot": 0, "type": "bolt", "level": 1, "cooldown": 0}],
                             "enemies": [{"id": 1, "type": "boss", "dist": 60, "hp": 500, "maxHp": 500}]})
            self.step(page, 1)
            outcomes.append(self.snap(page)["enemies"][0]["hp"])
        expect(outcomes[0] == outcomes[1], "同 seed 暴击结果不可复现")
        # slow: apply, decay, refresh, immune
        self.load(page, {"wave": 1, "phase": "wave", "tide": "low", "tick": 0, "waveStartTick": 999,
                         "towers": [{"plot": 5, "type": "frost", "level": 1, "cooldown": 0}],
                         "enemies": [{"id": 1, "type": "brute", "dist": 560, "hp": 170}, {"id": 2, "type": "wisp", "dist": 600, "hp": 80}]})
        self.step(page, 1)
        e = {x["id"]: x for x in self.snap(page)["enemies"]}
        expect(e[1]["slowPct"] == 40 and e[1]["slowTicks"] == 23, f"减速状态不对: {e[1]}")
        expect(abs(e[1]["dist"] - 569.0) < 1e-6, f"减速首拍位移不对: {e[1]['dist']}")
        expect(e[2]["slowPct"] == 0 and e[2]["slowTicks"] == 0 and abs(e[2]["dist"] - 626.0) < 1e-6, f"水母不应被减速: {e[2]}")
        self.step(page, 20)  # tick 21: second pulse refreshes slow
        e = {x["id"]: x for x in self.snap(page)["enemies"]}
        expect(e[1]["slowPct"] == 40 and e[1]["slowTicks"] == 23 and e[1]["hp"] == 168, f"第二发脉冲应刷新减速/扣血: {e[1]}")
        self.step(page, 19)  # tick 40: slow decayed to 4 remaining ticks
        e = {x["id"]: x for x in self.snap(page)["enemies"]}
        expect(e[1]["slowPct"] == 40 and e[1]["slowTicks"] == 4, f"减速衰减节奏不对: {e[1]}")
        # boss slow-immune
        self.load(page, {"wave": 6, "phase": "wave", "tide": "low", "tick": 0, "waveStartTick": 999,
                         "towers": [{"plot": 5, "type": "frost", "level": 1, "cooldown": 0}],
                         "enemies": [{"id": 1, "type": "boss", "dist": 560, "hp": 575}]})
        self.step(page, 1)
        b = self.snap(page)["enemies"][0]
        expect(b["slowPct"] == 0 and b["slowTicks"] == 0 and b["hp"] == 574 and abs(b["dist"] - 568.0) < 1e-6, f"潮王免疫减速不对: {b}")
        self.close_session(sess)
        return f"护甲下限/暴击(100 seed {crits} 次, 可复现)/减速 40% 位移 9 与刷新/水母潮王免疫 全部正确"

    def check_B6(self):
        sess = self.open_default()
        page = sess["page"]
        self.call(page, "start")
        self.load(page, {"wave": 1, "phase": "wave", "tide": "low", "tick": 0, "waveStartTick": 999,
                         "towers": [{"plot": 0, "type": "mortar", "level": 1, "cooldown": 0}],
                         "enemies": [{"id": 1, "type": "brute", "dist": 60, "hp": 170},
                                     {"id": 2, "type": "crawler", "dist": 80, "hp": 60},
                                     {"id": 3, "type": "shell", "dist": 190, "hp": 110}]})
        self.step(page, 1)
        e = {x["id"]: x for x in self.snap(page)["enemies"]}
        expect(e[1]["hp"] == 136 and e[2]["hp"] == 20 and e[3]["hp"] == 110, f"轰炉溅射不对: {[(k, v['hp']) for k, v in e.items()]}")
        self.load(page, {"wave": 1, "phase": "wave", "tide": "low", "tick": 0, "waveStartTick": 999,
                         "towers": [{"plot": 0, "type": "arc", "level": 1, "cooldown": 0}],
                         "enemies": [{"id": 1, "type": "crawler", "dist": 100, "hp": 60},
                                     {"id": 2, "type": "crawler", "dist": 130, "hp": 60},
                                     {"id": 3, "type": "wisp", "dist": 160, "hp": 80},
                                     {"id": 4, "type": "crawler", "dist": 180, "hp": 60}]})
        self.step(page, 1)
        e = {x["id"]: x for x in self.snap(page)["enemies"]}
        expect(e[4]["hp"] == 30 and e[3]["hp"] == 64 and e[2]["hp"] == 49 and e[1]["hp"] == 60,
               f"链雷 3 跳衰减/上限/护甲不对: {[(k, v['hp']) for k, v in e.items()]}")
        self.close_session(sess)
        return "轰炉 70px 溅射（目标/近邻/圈外）；链雷 3 跳 30/18/11、wisp 扣甲 2、第 4 个未命中"

    def check_B7(self):
        sess = self.open_default()
        page = sess["page"]
        self.call(page, "start")
        # prep countdown -> wave start -> spawn timing
        self.load(page, {"wave": 1, "phase": "prep", "tick": 0, "prepTicks": 3, "waveStartTick": 0})
        self.step(page, 2)
        s = self.snap(page)
        expect(s["phase"] == "prep" and s["prepTicks"] == 1, "整备倒计时不对")
        self.step(page, 1)
        s = self.snap(page)
        expect(s["phase"] == "wave" and s["prepTicks"] == 0 and s["waveStartTick"] == 4 and s["lastEvent"] == "wave_start", f"整备归零未开波: {s['phase']}/{s['prepTicks']}/{s['waveStartTick']}")
        self.step(page, 1)
        s = self.snap(page)
        expect(s["lastEvent"] == "spawn" and len(s["enemies"]) == 1 and abs(s["enemies"][0]["dist"] - 22) < 1e-6, "首怪生成时机不对")
        # early call: +10 score, no gold, prep 0, wave starts tick+1
        self.load(page, {"wave": 1, "phase": "prep", "tick": 0, "prepTicks": 25, "gold": 300, "score": 100})
        bonus = self.call(page, "callWave")
        s = self.snap(page)
        expect(bonus == 10 and s["score"] == 110 and s["gold"] == 300, f"提前开波奖励不对: bonus={bonus} score={s['score']} gold={s['gold']}")
        expect(s["phase"] == "wave" and s["prepTicks"] == 0 and s["waveStartTick"] == 1 and s["lastEvent"] == "call_wave", "提前开波状态不对")
        self.step(page, 1)
        expect(self.snap(page)["lastEvent"] == "spawn" and abs(self.snap(page)["enemies"][0]["dist"] - 22) < 1e-6, "提前开波后首怪时机不对")
        expect(self.call(page, "callWave") == 0, "wave 阶段 callWave 应返回 0")
        # leaks, wave clear, tide switch, victory bonus covered in B10; boss leak -> gameover before clear
        self.load(page, {"wave": 6, "phase": "wave", "tide": "high", "tick": 0, "waveStartTick": 999, "lives": 20,
                         "enemies": [{"id": 1, "type": "boss", "dist": 1315, "hp": 575, "maxHp": 575}]})
        self.step(page, 1)
        s = self.snap(page)
        expect(s["status"] == "gameover" and s["lives"] == 0 and s["leaked"] == 1 and s["lastEvent"] == "gameover", "潮王漏怪未判负")
        expect(self.step(page, 5) == 0, "gameover 后仍可推进 tick")
        self.close_session(sess)
        return "整备 3→0 开波、首怪 tick 精确、提前开波 +10 分不加金币、潮王漏怪直接 gameover"

    def check_B8(self):
        def play(sess):
            page = sess["page"]
            self.call(page, "start")
            self.load(page, {"seed": 424242, "wave": 1, "phase": "prep", "tick": 0, "prepTicks": 20, "gold": 260, "lives": 20, "score": 0})
            self.call(page, "build", 0, "bolt")
            self.call(page, "build", 1, "bolt")
            self.call(page, "build", 13, "arc")
            self.step(page, 200)
            s = self.snap(page)
            s.pop("best", None)
            return s

        s1 = self.open_default()
        s2 = self.open_default()
        a = play(s1)
        b = play(s2)
        expect(a == b, f"同 seed 同操作状态不一致: {compare_snaps(a, b)[:3]}")
        expect(a["tick"] == 200, "推进 tick 数不对")
        self.call(s1["page"], "restart")
        c = play(s1)
        expect(c == a, "重开后重放状态不一致")
        self.close_session(s1)
        self.close_session(s2)
        return "两页面同 seed 同操作 200 tick 快照逐字段相等；restart 重放相等"

    def check_B9(self):
        sess = self.open_default()
        page = sess["page"]
        self.call(page, "start")
        self.load(page, {"wave": 1, "phase": "wave", "tide": "low", "tick": 0, "waveStartTick": 999, "score": 100,
                         "towers": [{"plot": 0, "type": "bolt", "level": 1, "cooldown": 0}],
                         "enemies": [{"id": 1, "type": "crawler", "dist": 60, "hp": 20}]})
        self.step(page, 1)
        s = self.snap(page)
        expect(s["kills"] == 1 and s["score"] == 106 and s["best"] == 106, f"击杀后 best 不对: score={s['score']} best={s['best']}")
        expect(page.evaluate("() => window.localStorage.getItem('tideforge.best')") == "106", "localStorage best 未写入")
        self.load(page, {"wave": 1, "phase": "prep", "tick": 0, "prepTicks": 10, "score": 50})
        expect(self.snap(page)["best"] == 106, "loadScenario 不应降低 best")
        page.reload(wait_until="load")
        page.wait_for_function("() => window.__TIDEFORGE__ && window.__TIDEFORGE_READY__", timeout=20000)
        expect(self.snap(page)["best"] == 106 and self.text(page, "hud-best") == "000106", "刷新后 best 未恢复")
        self.close_session(sess)
        return "击杀后 best=106 写入 localStorage；loadScenario 不降 best；刷新后 HUD 恢复 000106"

    def check_B10(self):
        sess = self.open_default()
        page = sess["page"]
        out = self.run_bot(page, scn.REFERENCE_PLAN, call_early=True)
        fin = out["final"]
        expect(fin["status"] == "victory" and fin["wave"] == 6 and fin["tide"] == "high", f"参考打法未通关: {fin['status']} wave={fin['wave']}")
        expect(fin["lives"] == 16 and fin["kills"] == 64 and fin["leaked"] == 3, f"参考打法结果不对: lives={fin['lives']} kills={fin['kills']} leaked={fin['leaked']}")
        expect(fin["kills"] + fin["leaked"] == 67, "击杀+漏怪应等于 67")
        expect(fin["score"] == 993 and fin["gold"] == 118 and fin["tick"] == 876, f"参考打法数值不对: score={fin['score']} gold={fin['gold']} tick={fin['tick']}")
        expect(self.text(page, "overlay-title") == "VICTORY", "通关后未显示 VICTORY")
        expect("993" in self.text(page, "overlay-detail") and "16" in self.text(page, "overlay-detail"), "VICTORY 详情缺得分/核心")
        out2 = self.run_bot(page, scn.REFERENCE_PLAN, call_early=False)
        fin2 = out2["final"]
        expect(fin2["status"] == "victory" and fin2["lives"] == 16, "等待整备打法未通关")
        expect(fin2["score"] == 933, f"等待整备得分应为 933（提前开波少 6×10）: {fin2['score']}")
        self.close_session(sess)
        return "参考打法：victory/lives=16/kills=64/leaked=3/score=993/tick=876；等待整备 933 分；VICTORY 遮罩正确"

    def check_B11(self):
        sess = self.open_default()
        page = sess["page"]
        total_ticks = 0
        for entry in scn.SCENARIOS:
            oracle_snaps = scn.run_oracle_scenario(Oracle, DEFAULT_CONFIG, entry)
            browser_snaps = self.replay_browser(page, entry, DEFAULT_CONFIG)
            total_ticks += len(oracle_snaps)
            for i, (o, b) in enumerate(zip(oracle_snaps, browser_snaps)):
                diffs = compare_snaps(o, b, f"{entry['name']}.tick{i + 1}")
                expect(not diffs, f"oracle 不一致 {entry['name']} tick {i + 1}: {diffs[:3]}")
        o_final, o_done = scn.run_oracle_plan(Oracle, DEFAULT_CONFIG, scn.REFERENCE_PLAN, call_early=True)
        out = self.run_bot(page, scn.REFERENCE_PLAN, call_early=True)
        diffs = compare_snaps(o_final, out["final"], "plan")
        expect(not diffs, f"参考打法 oracle 不一致: {diffs[:4]}")
        expect(o_done == out["planDone"], "plan 进度不一致")
        self.close_session(sess)
        return f"18 场景 / {total_ticks} tick 全字段对拍一致；参考打法终局对拍一致（{o_done} 步）"

    def check_B12(self):
        sess = self.open_default()
        page = sess["page"]
        self.call(page, "start")
        done = self.step(page, 700)
        s = self.snap(page)
        expect(done == 548 and s["status"] == "gameover" and s["wave"] == 3, f"空守结果不对: done={done} status={s['status']} wave={s['wave']}")
        expect(s["lives"] == 0 and s["leaked"] == 20 and s["kills"] == 0, f"空守漏怪不对: lives={s['lives']} leaked={s['leaked']} kills={s['kills']}")
        expect(self.text(page, "overlay-title") == "DEFEAT", "空守后未显示 DEFEAT")
        out = self.run_bot(page, scn.LOW_ONLY_PLAN, call_early=True)
        fin = out["final"]
        expect(fin["status"] == "gameover" and fin["wave"] == 6 and fin["lives"] == 0, f"只守低潮应失败: {fin['status']} wave={fin['wave']} lives={fin['lives']}")
        expect(fin["leaked"] == 17 and fin["kills"] == 45, f"只守低潮漏怪不对: leaked={fin['leaked']} kills={fin['kills']}")
        self.close_session(sess)
        return "空守：第 3 波 gameover（20 漏怪、0 击杀）；只守礁道：第 6 波失败（17 漏怪、45 击杀）"

    # ═════════════════════ C · DOM / interaction ═════════════════════
    def check_C1(self):
        sess = self.open_default(best=480)
        page = sess["page"]
        expect(self.text(page, "hud-wave") == "1/6" and self.text(page, "hud-tide") == "低潮" and self.text(page, "hud-gold") == "260", "初始 HUD 不对")
        expect(self.text(page, "hud-score") == "000000" and self.text(page, "hud-best") == "000480" and self.text(page, "hud-kills") == "0", "初始 HUD 数字格式不对")
        expect(page.locator('[data-testid="hud-tide"]').get_attribute("data-tide") == "low", "hud-tide data-tide 不对")
        self.call(page, "start")
        self.load(page, {"wave": 3, "tide": "low", "phase": "prep", "prepTicks": 12, "gold": 118, "lives": 18, "score": 312, "kills": 22, "leaked": 2})
        expect(self.text(page, "hud-wave") == "3/6" and self.text(page, "hud-prep") == "准备 12", "wave/prep 文本不对")
        expect(page.locator('[data-testid="hud-prep"]').get_attribute("data-value") == "12", "hud-prep data-value 不对")
        expect(self.text(page, "hud-gold") == "118" and self.text(page, "hud-lives") == "18" and self.text(page, "hud-score") == "000312" and self.text(page, "hud-kills") == "22", "HUD 数值不对")
        self.load(page, {"wave": 4, "tide": "high", "phase": "wave", "tick": 10, "waveStartTick": 11})
        expect(self.text(page, "hud-tide") == "高潮" and page.locator('[data-testid="hud-tide"]').get_attribute("data-tide") == "high", "高潮 HUD 不对")
        expect(self.text(page, "hud-prep") == "进行中", "wave 阶段 hud-prep 应为进行中")
        # overlay states
        self.call(page, "setPaused", True)
        expect(self.text(page, "overlay-title") == "PAUSED" and page.locator('[data-testid="overlay"]').is_visible(), "PAUSED 遮罩不对")
        self.call(page, "setPaused", False)
        expect(page.locator('[data-testid="overlay"]').is_hidden(), "running 时 overlay 应隐藏")
        self.load(page, {"status": "gameover", "wave": 3, "lives": 0, "score": 240, "gold": 100, "phase": "wave"})
        expect(self.text(page, "overlay-title") == "DEFEAT", "DEFEAT 标题不对")
        d = self.text(page, "overlay-detail")
        expect("240" in d and "3/6" in d, f"DEFEAT 详情缺分数/波次: {d}")
        self.load(page, {"status": "victory", "wave": 6, "lives": 16, "score": 993, "gold": 118, "phase": "wave"})
        expect(self.text(page, "overlay-title") == "VICTORY", "VICTORY 标题不对")
        d = self.text(page, "overlay-detail")
        expect("993" in d and "16" in d and "480" in d, f"VICTORY 详情缺得分/核心/最佳: {d}")
        self.close_session(sess)
        return "HUD 9 项格式正确；READY/PAUSED/DEFEAT/VICTORY 四态标题与详情正确；running 遮罩隐藏"

    def check_C2(self):
        sess = self.open_default()
        page = sess["page"]
        expect(self.text(page, "btn-start") == "开始" and page.locator('[data-testid="btn-start"]').is_enabled(), "初始开始按钮不对")
        expect(page.locator('[data-testid="btn-pause"]').is_disabled() and page.locator('[data-testid="btn-call"]').is_disabled(), "初始暂停/催波应禁用")
        page.locator('[data-testid="btn-start"]').click()
        expect(self.snap(page)["status"] == "running" and self.text(page, "btn-start") == "进行中" and page.locator('[data-testid="btn-start"]').is_disabled(), "开始后按钮状态不对")
        expect(self.text(page, "btn-call") == "提前开波 +10 分" and page.locator('[data-testid="btn-call"]').is_enabled(), "提前开波按钮不对")
        page.locator('[data-testid="btn-call"]').click()
        s = self.snap(page)
        expect(s["phase"] == "wave" and s["lastEvent"] == "call_wave" and s["score"] == 10, "提前开波按钮无效")
        page.locator('[data-testid="btn-pause"]').click()
        expect(self.snap(page)["status"] == "paused" and self.text(page, "btn-pause") == "继续" and self.text(page, "btn-start") == "继续", "暂停按钮不对")
        page.locator('[data-testid="btn-start"]').click()
        expect(self.snap(page)["status"] == "running", "继续按钮无效")
        page.locator('[data-testid="btn-restart"]').click()
        expect(self.snap(page)["tick"] == 0 and self.snap(page)["lastEvent"] == "restart", "重开按钮无效")
        # keyboard
        page.keyboard.press("1")
        expect(self.snap(page)["selectedBuild"] == "bolt", "按键 1 未选中弩炮")
        page.keyboard.press("4")
        expect(self.snap(page)["selectedBuild"] == "arc", "按键 4 未选中链雷")
        page.keyboard.press("Escape")
        expect(self.snap(page)["selectedBuild"] is None, "Esc 未取消选择")
        expect(self.call(page, "build", 13, "arc") is True, "build 失败")
        self.click_plot(page, 13)
        expect(self.snap(page)["selectedPlot"] == 13, "点击塔位未选中")
        page.keyboard.press("t")
        expect(self.snap(page)["towers"][0]["policy"] == "last", "T 未切目标策略")
        page.keyboard.press("u")
        expect(self.snap(page)["towers"][0]["level"] == 2 and self.snap(page)["gold"] == 75, "U 未升级")
        page.keyboard.press("x")
        expect(self.snap(page)["towers"] == [] and self.snap(page)["gold"] == 204, "X 未出售")
        page.keyboard.press("p")
        expect(self.snap(page)["status"] == "paused", "P 未暂停")
        page.keyboard.press("p")
        expect(self.snap(page)["status"] == "running", "P 未继续")
        page.keyboard.press("r")
        expect(self.snap(page)["tick"] == 0 and self.snap(page)["lastEvent"] == "restart", "R 未重开")
        page.keyboard.press("Space")
        expect(self.snap(page)["phase"] == "wave" and self.snap(page)["lastEvent"] == "call_wave", "空格未提前开波")
        # click-to-build / select / deselect
        page.locator('[data-testid="btn-restart"]').click()
        page.locator('[data-testid="tower-btn-frost"]').click()
        expect(self.snap(page)["selectedBuild"] == "frost", "塔键未选中")
        self.click_plot(page, 4)
        expect(len(self.snap(page)["towers"]) == 1 and self.snap(page)["towers"][0]["type"] == "frost", "点击塔位未建造")
        self.click_plot(page, 4)
        expect(self.snap(page)["selectedPlot"] == 4 and self.snap(page)["selectedBuild"] is None, "再次点击未选中塔")
        pt = page.evaluate("() => window.__TIDEFORGE__.tileClientPoint(11, 0)")
        page.mouse.click(pt["x"], pt["y"])
        expect(self.snap(page)["selectedPlot"] is None and self.snap(page)["selectedBuild"] is None, "点空地未取消选择")
        self.close_session(sess)
        return "按钮文案/禁用态/点击；1-4/U/X/T/Space/P/R/Esc；点塔建造/选塔/点空地取消 全部正确"

    def check_C3(self):
        sess = self.open_default()
        page = sess["page"]
        page.locator('[data-testid="btn-start"]').click()
        expect(self.text(page, "tower-info-name") == "未选择" and self.text(page, "tower-info-level") == "—", "未选择态不对")
        for tid in ("btn-upgrade", "btn-sell", "btn-policy"):
            expect(page.locator(f'[data-testid="{tid}"]').is_disabled(), f"{tid} 未选择时应禁用")
        page.locator('[data-testid="tower-btn-bolt"]').click()
        expect(self.text(page, "tower-info-name") == "弩炮 BOLT" and self.text(page, "tower-info-level") == "建造预览", "建造预览态不对")
        stats = self.text(page, "tower-info-stats")
        expect("伤害 22" in stats and "射程 150" in stats and "暴击 20%" in stats, f"弩炮预览数值不对: {stats}")
        page.locator('[data-testid="tower-btn-frost"]').click()
        self.click_plot(page, 4)
        self.click_plot(page, 4)
        expect(self.text(page, "tower-info-name") == "霜塔 FROST" and self.text(page, "tower-info-level") == "Lv.1/3", "选中塔信息不对")
        expect("减速 40%" in self.text(page, "tower-info-stats"), "霜塔数值缺减速")
        expect(page.locator('[data-testid="btn-policy"]').is_disabled(), "霜塔策略按钮应禁用")
        page.locator('[data-testid="btn-upgrade"]').click()
        expect(self.text(page, "tower-info-level") == "Lv.2/3" and self.text(page, "btn-upgrade") == "升级 $90", "升级后信息不对")
        page.locator('[data-testid="btn-upgrade"]').click()
        expect(self.text(page, "tower-info-level") == "Lv.3/3" and self.text(page, "btn-upgrade") == "已满级" and page.locator('[data-testid="btn-upgrade"]').is_disabled(), "满级状态不对")
        self.load(page, {"wave": 1, "phase": "prep", "tide": "low", "tick": 0, "prepTicks": 30, "gold": 300})
        page.locator('[data-testid="tower-btn-arc"]').click()
        self.click_plot(page, 13)
        self.click_plot(page, 13)
        expect(self.text(page, "btn-policy") == "目标: 最前" and page.locator('[data-testid="btn-policy"]').is_enabled(), "链雷策略按钮不对")
        page.locator('[data-testid="btn-policy"]').click()
        expect(self.text(page, "btn-policy") == "目标: 最后" and self.snap(page)["towers"][0]["policy"] == "last", "策略按钮未轮转")
        self.close_session(sess)
        return "未选择/建造预览/选中塔三态；霜塔策略禁用；Lv.3 已满级；策略按钮轮转"

    def check_C4(self):
        sess = self.open_default()
        page = sess["page"]
        page.locator('[data-testid="btn-start"]').click()
        page.locator('[data-testid="btn-call"]').click()
        expect(page.locator('[data-testid="toast"]').is_visible(), "提前开波无 toast")
        t = self.text(page, "toast")
        expect("提前开波" in t and "+10" in t, f"提前开波 toast 文案不对: {t}")
        self.step(page, 20)
        expect(page.locator('[data-testid="toast"]').is_hidden(), "toast 未自动隐藏")
        self.load(page, {"wave": 1, "phase": "wave", "tide": "low", "tick": 0, "waveStartTick": 1, "lives": 20, "gold": 260, "score": 0})
        self.step(page, 152)
        expect(page.locator('[data-testid="toast"]').is_visible(), "清波无 toast")
        t = self.text(page, "toast")
        expect("第 1 波清空" in t and "+30" in t, f"清波 toast 文案不对: {t}")
        self.step(page, 20)
        expect(page.locator('[data-testid="toast"]').is_hidden(), "清波 toast 未隐藏")
        self.load(page, {"wave": 1, "phase": "prep", "tick": 0, "prepTicks": 2})
        self.step(page, 2)
        t = self.text(page, "toast")
        expect(page.locator('[data-testid="toast"]').is_visible() and "第 1 波" in t and "低潮" in t, f"自动开波 toast 不对: {t}")
        # sound toggle persistence
        expect(page.locator('[data-testid="btn-sound"]').get_attribute("aria-pressed") == "true" and self.text(page, "btn-sound") == "音效 开", "音效默认态不对")
        page.locator('[data-testid="btn-sound"]').click()
        expect(page.locator('[data-testid="btn-sound"]').get_attribute("aria-pressed") == "false" and self.text(page, "btn-sound") == "音效 关", "音效关闭态不对")
        expect(page.evaluate("() => window.localStorage.getItem('tideforge.sound')") == "0", "音效关闭未持久化")
        page.reload(wait_until="load")
        page.wait_for_function("() => window.__TIDEFORGE__ && window.__TIDEFORGE_READY__", timeout=20000)
        expect(page.locator('[data-testid="btn-sound"]').get_attribute("aria-pressed") == "false", "刷新后音效状态未恢复")
        page.locator('[data-testid="btn-sound"]').click()
        expect(page.evaluate("() => window.localStorage.getItem('tideforge.sound')") == "1", "音效开启未持久化")
        self.close_session(sess)
        return "提前开波/清波/自动开波 toast 文案与显隐正确；音效开关 aria-pressed/文案/localStorage/刷新恢复正确"

    # ═════════════════════ D · layout / tokens / a11y ═════════════════════
    def check_D1(self):
        sess = self.open_default()
        page = sess["page"]
        visible = ["app", "hud", "hud-wave", "hud-tide", "hud-prep", "hud-gold", "hud-lives", "hud-score",
                   "hud-best", "hud-kills", "hud-seed", "stage", "board", "overlay", "overlay-title",
                   "overlay-detail", "sidebar", "tower-bar", "tower-btn-bolt", "tower-btn-frost",
                   "tower-btn-mortar", "tower-btn-arc", "tower-info", "btn-start", "btn-pause", "btn-call",
                   "btn-restart", "btn-sound", "legend"]
        hidden = [tid for tid in visible if not page.locator(f'[data-testid="{tid}"]').is_visible()]
        expect(not hidden, f"桌面不可见: {hidden}")
        m = page.evaluate("() => ({ sw: document.documentElement.scrollWidth, sh: document.documentElement.scrollHeight, iw: innerWidth, ih: innerHeight })")
        expect(m["sw"] <= m["iw"] + 1, f"横向溢出: {m}")
        expect(m["sh"] <= 722, f"纵向溢出: {m}")
        rect = page.evaluate("() => { const b = document.querySelector('[data-testid=\"board\"]').getBoundingClientRect(); const s = document.querySelector('[data-testid=\"sidebar\"]').getBoundingClientRect(); return { bw: b.width, bh: b.height, br: b.right, bb: b.bottom, sr: s.right, sb: s.bottom }; }")
        expect(rect["bw"] >= 860 and rect["bh"] >= 480, f"棋盘尺寸不足: {rect}")
        expect(rect["br"] <= 1280 and rect["bb"] <= 720 and rect["sr"] <= 1280 and rect["sb"] <= 720, f"棋盘/侧栏超出视口: {rect}")
        self.close_session(sess)
        return f"1280×720 无横/纵溢出；{len(visible)} 项可见；棋盘 {rect['bw']:.0f}×{rect['bh']:.0f}；侧栏在视口内"

    def check_D2(self):
        sess = self.open_default(viewport=(390, 844), mobile=True)
        page = sess["page"]
        m = page.evaluate("() => ({ sw: document.documentElement.scrollWidth, bw: document.body.scrollWidth, iw: innerWidth })")
        expect(m["sw"] <= 391 and m["bw"] <= 391, f"移动端横向溢出: {m}")
        rect = page.evaluate("() => { const r = document.querySelector('[data-testid=\"board\"]').getBoundingClientRect(); return { w: r.width, h: r.height, r: r.right }; }")
        expect(rect["w"] >= 330 and rect["r"] <= 391, f"移动端棋盘尺寸/位置不对: {rect}")
        for tid in ("hud", "board", "tower-bar", "tower-btn-bolt", "tower-btn-frost", "tower-btn-mortar",
                    "tower-btn-arc", "sidebar", "legend", "btn-start", "btn-call"):
            expect(page.locator(f'[data-testid="{tid}"]').is_visible(), f"移动端不可见: {tid}")
        page.locator('[data-testid="btn-start"]').tap()
        expect(self.snap(page)["status"] == "running", "移动端点开始无效")
        page.locator('[data-testid="tower-btn-bolt"]').tap()
        expect(self.snap(page)["selectedBuild"] == "bolt", "移动端点塔键无效")
        pt = page.evaluate("(i) => window.__TIDEFORGE__.plotClientPoint(i)", 0)
        page.touchscreen.tap(pt["x"], pt["y"])
        s = self.snap(page)
        expect(len(s["towers"]) == 1 and s["towers"][0]["type"] == "bolt" and s["gold"] == 200, "移动端点塔位未建造")
        expect(not sess["errors"], f"移动端报错: {sess['errors'][:2]}")
        self.close_session(sess)
        return f"390×844 无横向溢出；棋盘宽 {rect['w']:.0f}px；点开始/塔键/塔位建造成功（gold=200）"

    def check_D3(self):
        sess = self.open_default()
        page = sess["page"]
        c = page.evaluate(
            "() => { const s = getComputedStyle(document.documentElement);"
            " const g = (n) => s.getPropertyValue(n).trim().toLowerCase();"
            " return { ink: g('--c-ink'), ink2: g('--c-ink2'), sea: g('--c-sea'), foam: g('--c-foam'),"
            " amber: g('--c-amber'), ember: g('--c-ember'), ice: g('--c-ice'), violet: g('--c-violet'),"
            " coral: g('--c-coral'), text: g('--c-text'), muted: g('--c-muted'),"
            " font: g('--font-display'), board: g('--board-width'), sidebar: g('--sidebar-width') }; }"
        )
        col = TOKENS["color"]
        pairs = {"ink": "ink", "ink2": "ink2", "sea": "sea", "foam": "foam", "amber": "amber", "ember": "ember",
                 "ice": "ice", "violet": "violet", "coral": "coral", "text": "text", "muted": "muted"}
        for var, key in pairs.items():
            expect(c[var] == col[key].lower(), f"--c-{var} 未生效: {c[var]} != {col[key]}")
        expect("bahnschrift" in c["font"], f"--font-display 未生效: {c['font']}")
        expect(c["board"] == "880px" and c["sidebar"] == "300px", f"布局 token 未生效: {c['board']}/{c['sidebar']}")
        self.close_session(sess)
        return "11 个颜色 token + 字体 + 880/300 布局变量计算值与 design/tokens.json 一致"

    def check_D4(self):
        sess = self.open_default()
        page = sess["page"]
        c = TOKENS["color"]
        ink, ink2 = hex_rgb(c["ink"]), hex_rgb(c["ink2"])
        pairs = [("正文/ink", c["text"], ink, 7.0), ("muted/ink2", c["muted"], ink2, 4.5),
                 ("amber/ink", c["amber"], ink, 4.5), ("coral/ink", c["coral"], ink, 4.5),
                 ("foam/ink", c["foam"], ink, 4.5), ("sand/ink2", c["sand"], ink2, 4.5)]
        ratios = []
        for name, fg, bg, minimum in pairs:
            r = contrast(hex_rgb(fg), bg)
            ratios.append(f"{name}={r:.1f}")
            expect(r >= minimum, f"{name} 对比度 {r:.2f} < {minimum}")
        body = page.evaluate("() => { const s = getComputedStyle(document.body); return { color: s.color, bg: s.backgroundColor }; }")
        expect(body["color"] == "rgb(234, 246, 244)", f"body 文字色与 token 不一致: {body['color']}")
        expect(body["bg"] == "rgb(7, 17, 26)", f"body 背景色与 token 不一致: {body['bg']}")
        self.close_session(sess)
        return "对比度 " + " ".join(ratios) + "（均 ≥ 阈值）"

    def check_D5(self):
        sess = self.open_default()
        page = sess["page"]
        resources = page.evaluate("() => performance.getEntriesByType('resource').map((r) => r.name)")
        expect(resources, "未加载任何本地资源")
        ext = [r for r in resources if not r.startswith(self._base) and not r.startswith("data:")]
        expect(not ext, f"外部资源: {ext[:3]}")
        html = (self.submission / "index.html").read_text(encoding="utf-8")
        expect("http://" not in html and "https://" not in html, "index.html 含外部 URL")
        for tag in ("<img", "<audio", "<video"):
            expect(tag not in html, f"index.html 含 {tag} 资源")
        for rel in ("styles.css", "src/engine.js", "src/render.js", "src/main.js", "src/sound.js"):
            p = self.submission / rel
            if p.exists():
                text = p.read_text(encoding="utf-8")
                expect("http://" not in text and "https://" not in text, f"{rel} 含外部 URL")
        assets = [p.name for p in self.submission.rglob("*") if p.suffix.lower() in (".png", ".jpg", ".jpeg", ".gif", ".webp", ".mp3", ".wav", ".ogg", ".woff", ".woff2", ".ttf", ".otf")]
        assets = [a for a in assets if "tests" not in a and "evidence" not in a]
        expect(not assets, f"参考解含第三方素材/字体/音频文件: {assets[:5]}")
        self.close_session(sess)
        return f"资源 {len(resources)} 个全部同源；无外部 URL / 图片 / 音频 / 字体文件"

    # ═════════════════════ E · visuals ═════════════════════
    def _vis(self, scenario, **kw):
        sess = self.open_default(**kw)
        self.load(sess["page"], scenario)
        sess["page"].wait_for_timeout(120)
        img = self.shot(sess["page"])
        rect = self.board_rect(sess["page"])
        return sess, img, rect

    def check_E1(self):
        sess, img, rect = self._vis(VIS_LOW)
        bg = self.pixel(img, rect, 11 * 60 + 30, 30)
        h, s, v = hsv(bg)
        expect(v <= 0.22, f"背景过亮: {bg} {hsv(bg)}")
        expect(h >= 190 and s >= 0.4, f"背景非深墨蓝: {bg} {hsv(bg)}")
        sand = self.pixel(img, rect, 1 * 60 + 30, 1 * 60 + 30)
        expect(hue_ok(sand, 30, 56, 0.30, 0.45), hue_msg("低潮礁道(1,1)", sand, 30, 56, 0.30, 0.45))
        teal = self.pixel(img, rect, 4 * 60 + 30, 7 * 60 + 30)
        expect(hue_ok(teal, 170, 200, 0.30, 0.35), hue_msg("低潮海道(4,7)", teal, 170, 200, 0.30, 0.35))
        self.close_session(sess)
        sess2, img2, rect2 = self._vis(VIS_HIGH)
        teal_h = self.pixel(img2, rect2, 4 * 60 + 30, 7 * 60 + 30)
        sand_h = self.pixel(img2, rect2, 1 * 60 + 30, 1 * 60 + 30)
        expect(hue_ok(teal_h, 160, 200, 0.30, 0.60), hue_msg("高潮海道(4,7)", teal_h, 160, 200, 0.30, 0.60))
        expect(hsv(sand_h)[2] <= 0.48 and hsv(sand_h)[2] < hsv(teal_h)[2], f"高潮礁道应压暗: {sand_h} {hsv(sand_h)}")
        low_plot = self.pixel(img, rect, 9 * 60 + 30 - 11, 6 * 60 + 30 + 11)
        expect(hsv(low_plot)[2] <= 0.25, f"低潮潮汐台应为暗塔位: {low_plot} {hsv(low_plot)}")
        high_plot = self.pixel(img2, rect2, 9 * 60 + 30 - 11, 6 * 60 + 30 + 11)
        expect(hue_ok(high_plot, 170, 205, 0.45, 0.35), hue_msg("高潮潮汐台(9,6)", high_plot, 170, 205, 0.45, 0.35))
        self.close_session(sess2)
        return f"背景 {hsv(bg)}；低潮沙 {hsv(sand)} / 青 {hsv(teal)}；高潮青 {hsv(teal_h)} / 沙暗 {hsv(sand_h)}；潮汐台 暗 {hsv(low_plot)} → 青 {hsv(high_plot)}"

    def check_E2(self):
        sess, img, rect = self._vis(VIS_LOW)
        checks = [
            ("弩炮", self.pixel(img, rect, 1 * 60 + 30, 2 * 60 + 30), 28, 48, 0.55, 0.85),
            ("霜塔", self.pixel(img, rect, 3 * 60 + 30, 2 * 60 + 30), 178, 200, 0.35, 0.85),
            ("轰炉", self.pixel(img, rect, 3 * 60 + 30, 5 * 60 + 30), 10, 28, 0.55, 0.85),
            ("链雷", self.pixel(img, rect, 5 * 60 + 30, 5 * 60 + 30), 245, 272, 0.30, 0.85),
        ]
        for name, rgb, h0, h1, s0, v0 in checks:
            expect(hue_ok(rgb, h0, h1, s0, v0), hue_msg(name, rgb, h0, h1, s0, v0))
        by_type = {e["type"]: e for e in self.snap(sess["page"])["enemies"]}
        enemy_checks = [
            ("crawler", 345, 360, 0.45, 0.80), ("runner", 35, 56, 0.20, 0.85),
            ("brute", 20, 40, 0.45, 0.60), ("shell", 195, 225, 0.15, 0.65), ("wisp", 315, 340, 0.25, 0.85),
        ]
        for etype, h0, h1, s0, v0 in enemy_checks:
            e = by_type[etype]
            rgb = self.pixel(img, rect, e["x"], e["y"])
            expect(hue_ok(rgb, h0, h1, s0, v0), hue_msg(f"enemy {etype}", rgb, h0, h1, s0, v0))
        self.close_session(sess)
        return "塔心 4 色 + 敌人 5 色 hue/S/V 全部命中阈值"

    def check_E3(self):
        sess, img, rect = self._vis(VIS_HIGH)
        normal_mortar = self.pixel(img, rect, 10 * 60 + 30, 7 * 60 + 30)   # plot 19
        drowned_mortar = self.pixel(img, rect, 10 * 60 + 30, 6 * 60 + 30)  # plot 15 (tide)
        normal_arc = self.pixel(img, rect, 7 * 60 + 30, 5 * 60 + 30)       # plot 13
        drowned_arc = self.pixel(img, rect, 12 * 60 + 30, 6 * 60 + 30)     # plot 16 (tide)
        expect(hsv(normal_mortar)[2] >= 0.9 and hsv(drowned_mortar)[2] <= 0.80, f"淹没轰炉未变暗: normal={hsv(normal_mortar)} drowned={hsv(drowned_mortar)}")
        expect(hsv(normal_arc)[2] >= 0.9 and hsv(drowned_arc)[2] <= 0.88, f"淹没链雷未变暗: normal={hsv(normal_arc)} drowned={hsv(drowned_arc)}")
        tw = {t["plot"]: t for t in self.snap(sess["page"])["towers"]}
        expect(tw[15]["submerged"] and tw[16]["submerged"] and not tw[19]["submerged"] and not tw[13]["submerged"], "submerged 状态与画面对应不上")
        self.close_session(sess)
        return f"轰炉 {hsv(normal_mortar)[2]}→{hsv(drowned_mortar)[2]}；链雷 {hsv(normal_arc)[2]}→{hsv(drowned_arc)[2]}（V 明显下降）"

    def check_E4(self):
        sess, img, rect = self._vis(VIS_LOW)
        self.call(sess["page"], "select", 0)
        sess["page"].wait_for_timeout(80)
        after = self.shot(sess["page"])
        diffs = [(x, y) for y in range(img.height) for x in range(img.width) if img.getpixel((x, y)) != after.getpixel((x, y))]
        expect(len(diffs) > 100, f"选中塔无视觉变化: diff={len(diffs)}")
        cx = rect["left"] + (1 * 60 + 30) * rect["width"] / 960.0
        cy = rect["top"] + (2 * 60 + 30) * rect["height"] / 540.0
        scale = rect["width"] / 960.0
        on_ring = 0
        near = 0
        for x, y in diffs:
            d = ((x - cx) ** 2 + (y - cy) ** 2) ** 0.5
            if abs(d - 150 * scale) <= 6:
                on_ring += 1
            if d <= 26 * scale:
                near += 1
        expect(on_ring >= 40, f"射程环半径 150 附近变化像素不足: {on_ring}")
        expect(near >= 20, f"塔心选中环变化像素不足: {near}")
        self.close_session(sess)
        return f"选中弩炮后差分 {len(diffs)} 像素；r=150 射程环带 {on_ring} 像素、塔心 26px 内 {near} 像素"

    def check_E5(self):
        ref2 = Image.open(REF_DIR / "ref-02-lowtide.png").convert("RGB")
        ref3 = Image.open(REF_DIR / "ref-03-hightide.png").convert("RGB")
        expect(ref2.size == (1280, 720) and ref3.size == (1280, 720), "参考图尺寸不是 1280×720")
        expect(Image.open(REF_DIR / "ref-05-mobile.png").size[0] == 780, "ref-05-mobile 应为 780 宽 @2x")

        def crop(img, rect):
            box = (int(round(rect["left"])), int(round(rect["top"])),
                   int(round(rect["left"] + rect["width"])), int(round(rect["top"] + rect["height"])))
            return img.crop(box)

        sess = self.open_default(best=480)
        self.load(sess["page"], REF_LOW)
        self.step(sess["page"], 1)
        sess["page"].wait_for_timeout(250)
        img = self.shot(sess["page"])
        rect = self.board_rect(sess["page"])
        expect(crop(img, rect).tobytes() == crop(ref2, rect).tobytes(), "ref-02 画布区域与重渲染不一致")
        diffs = [(a, b) for a, b in zip(pixels(img), pixels(ref2)) if a != b]
        expect(len(diffs) <= 200 and (not diffs or max(max(abs(x - y) for x, y in zip(a, b)) for a, b in diffs) <= 4), f"ref-02 HUD 抖动过大: {len(diffs)}")
        self.close_session(sess)
        sess2 = self.open_default(best=480)
        self.load(sess2["page"], REF_HIGH)
        self.step(sess2["page"], 1)
        sess2["page"].wait_for_timeout(250)
        img2 = self.shot(sess2["page"])
        rect2 = self.board_rect(sess2["page"])
        expect(crop(img2, rect2).tobytes() == crop(ref3, rect2).tobytes(), "ref-03 画布区域与重渲染不一致")
        diffs2 = [(a, b) for a, b in zip(pixels(img2), pixels(ref3)) if a != b]
        expect(len(diffs2) <= 200, f"ref-03 HUD 抖动过大: {len(diffs2)}")
        self.close_session(sess2)
        return f"ref-02/ref-03 画布区域逐像素一致；HUD 抖动 {len(diffs)}/{len(diffs2)} 像素（≤200，通道差 ≤4）"

    # ═════════════════════ S · sources / dedup ═════════════════════
    def check_S1(self):
        src = (ROOT / "docs/SOURCES_AND_LICENSES.md").read_text(encoding="utf-8")
        for kw in ("训练", "评测", "改写", "原创", "无真实", "CC BY 4.0", "MIT"):
            expect(kw in src, f"SOURCES_AND_LICENSES.md 缺关键词: {kw}")
        lic = (ROOT / "LICENSE").read_text(encoding="utf-8")
        expect("MIT License" in lic and "laisy25" in lic, "LICENSE 不是本项目 MIT")
        ldoc = (ROOT / "LICENSE-DOCS.md").read_text(encoding="utf-8")
        expect("CC BY 4.0" in ldoc and "训练" in ldoc, "LICENSE-DOCS 未覆盖 CC BY 4.0/训练")
        task = (ROOT / "task/TASK.md").read_text(encoding="utf-8")
        expect("塔防" in task and "Visual Coding" in task and "潮汐" in task, "TASK 场景/题型描述缺失")
        # identify.py fingerprint
        r = run_hidden([sys.executable, str(ROOT / "identify.py"), "--json"], cwd=ROOT, timeout=90)
        expect(r.returncode == 0, f"identify.py 失败: {r.stderr[:200]}")
        try:
            ident = json.loads(r.stdout)
        except Exception:
            raise AssertionError(f"identify.py --json 输出非 JSON: {r.stdout[:120]}")
        expect(isinstance(ident.get("fingerprint"), str) and len(ident["fingerprint"]) == 64, "identify 指纹格式不对")
        # cross-check against sibling deliveries (if present)
        cc = run_hidden([sys.executable, str(ROOT / "solution/tests/cross_check.py"), "--out", str(ROOT / "evidence/cross-check.txt")], cwd=ROOT, timeout=120)
        expect(cc.returncode == 0, f"cross_check 失败: {(cc.stderr or cc.stdout)[:200]}")
        txt = (ROOT / "evidence/cross-check.txt").read_text(encoding="utf-8")
        expect("identical content files: 0" in txt, f"与既有交付存在相同内容文件: {txt[-300:]}")
        return "来源/授权覆盖训练+评测+改写；MIT + CC BY 4.0；identify 指纹 64 hex；与既有交付内容文件 0 个相同"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--submission", default=str(ROOT / "solution"))
    ap.add_argument("--out", default=str(HERE / "result.json"))
    args = ap.parse_args()
    submission = Path(args.submission)
    if not submission.is_absolute():
        submission = (Path.cwd() / submission).resolve()
    if not (submission / "index.html").exists() and (submission / "solution/index.html").exists():
        submission = submission / "solution"
    if not (submission / "index.html").exists():
        print(f"❌ 提交根找不到 index.html: {submission}")
        sys.exit(2)
    v = Verifier(submission, Path(args.out))
    try:
        rep = v.run()
    finally:
        v.close_all()
    sys.exit(0 if rep["status"] == "resolved" else 1)


if __name__ == "__main__":
    main()
