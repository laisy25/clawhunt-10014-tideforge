"""UI / interaction / layout / accessibility tests for the reference build."""
from __future__ import annotations

import json

from tide_helpers import (
    DATA, ROOT, TOKENS, call, contrast, hex_rgb, load, sc, snap, step,
)

REQUIRED_TESTIDS = [
    "app", "hud", "hud-wave", "hud-tide", "hud-prep", "hud-gold", "hud-lives",
    "hud-score", "hud-best", "hud-kills", "hud-seed", "stage", "board", "overlay",
    "overlay-title", "overlay-detail", "toast", "sidebar", "tower-bar",
    "tower-btn-bolt", "tower-btn-frost", "tower-btn-mortar", "tower-btn-arc",
    "tower-info", "tower-info-name", "tower-info-level", "tower-info-stats",
    "btn-upgrade", "btn-sell", "btn-policy", "btn-start", "btn-pause", "btn-call",
    "btn-restart", "btn-sound", "legend",
]


def _click_plot(page, plot):
    pt = page.evaluate("(i) => window.__TIDEFORGE__.plotClientPoint(i)", plot)
    page.mouse.click(pt["x"], pt["y"])


def _text(page, testid):
    return page.locator(f'[data-testid="{testid}"]').inner_text().strip()


def test_required_testids_and_canvas(open_page):
    page, errors = open_page()
    for tid in REQUIRED_TESTIDS:
        assert page.locator(f'[data-testid="{tid}"]').count() == 1, f"missing testid {tid}"
    assert page.evaluate("() => { const c = document.querySelector('[data-testid=\"board\"]'); return c.tagName + ':' + c.width + 'x' + c.height; }") == "CANVAS:960x540"
    assert page.evaluate("() => document.querySelector('[data-testid=\"board\"]').getContext('2d') !== null")
    assert page.locator('[data-testid="tower-btn-bolt"]').get_attribute("data-type") == "bolt"
    assert errors == []


def test_hud_text_formats(open_page):
    page, _ = open_page(best=480)
    assert _text(page, "hud-wave") == "1/6"
    assert _text(page, "hud-tide") == "低潮"
    assert page.locator('[data-testid="hud-tide"]').get_attribute("data-tide") == "low"
    assert _text(page, "hud-gold") == "260"
    assert _text(page, "hud-lives") == "20"
    assert _text(page, "hud-score") == "000000"
    assert _text(page, "hud-best") == "000480"
    assert _text(page, "hud-kills") == "0"
    assert _text(page, "hud-seed") == "20261222"
    call(page, "start")
    load(page, sc(wave=3, tide="low", phase="prep", prepTicks=12, gold=118, lives=18, score=312, kills=22, leaked=2))
    assert _text(page, "hud-wave") == "3/6"
    assert _text(page, "hud-tide") == "低潮"
    assert _text(page, "hud-prep") == "准备 12"
    assert page.locator('[data-testid="hud-prep"]').get_attribute("data-value") == "12"
    assert _text(page, "hud-gold") == "118"
    assert _text(page, "hud-lives") == "18"
    assert _text(page, "hud-score") == "000312"
    assert _text(page, "hud-best") == "000480"
    assert _text(page, "hud-kills") == "22"
    load(page, sc(wave=4, tide="high", phase="wave", tick=10, waveStartTick=11))
    assert _text(page, "hud-tide") == "高潮"
    assert page.locator('[data-testid="hud-tide"]').get_attribute("data-tide") == "high"
    assert _text(page, "hud-prep") == "进行中"
    assert _text(page, "hud-wave") == "4/6"


def test_overlay_states(open_page):
    page, _ = open_page(best=480)
    assert page.locator('[data-testid="overlay"]').is_visible()
    assert _text(page, "overlay-title") == "READY"
    call(page, "start")
    assert page.locator('[data-testid="overlay"]').is_hidden()
    call(page, "setPaused", True)
    assert page.locator('[data-testid="overlay"]').is_visible()
    assert _text(page, "overlay-title") == "PAUSED"
    call(page, "setPaused", False)
    assert page.locator('[data-testid="overlay"]').is_hidden()
    load(page, sc(status="gameover", wave=3, lives=0, score=240, gold=100, phase="wave"))
    assert _text(page, "overlay-title") == "DEFEAT"
    assert page.locator('[data-testid="overlay"]').get_attribute("data-status") == "gameover"
    detail = _text(page, "overlay-detail")
    assert "240" in detail and "3/6" in detail
    load(page, sc(status="victory", wave=6, lives=16, score=993, gold=118, phase="wave"))
    assert _text(page, "overlay-title") == "VICTORY"
    assert page.locator('[data-testid="overlay"]').get_attribute("data-status") == "victory"
    detail = _text(page, "overlay-detail")
    assert "993" in detail and "16" in detail and "480" in detail


def test_buttons_state_and_click(open_page):
    page, _ = open_page()
    assert page.locator('[data-testid="btn-start"]').is_enabled()
    assert _text(page, "btn-start") == "开始"
    assert page.locator('[data-testid="btn-pause"]').is_disabled()
    assert page.locator('[data-testid="btn-call"]').is_disabled()
    assert page.locator('[data-testid="btn-restart"]').is_enabled()
    page.locator('[data-testid="btn-start"]').click()
    assert snap(page)["status"] == "running"
    assert page.locator('[data-testid="btn-start"]').is_disabled()
    assert _text(page, "btn-start") == "进行中"
    assert page.locator('[data-testid="btn-pause"]').is_enabled()
    assert page.locator('[data-testid="btn-call"]').is_enabled()
    assert _text(page, "btn-call") == "提前开波 +10 分"
    page.locator('[data-testid="btn-call"]').click()
    s = snap(page)
    assert s["phase"] == "wave" and s["lastEvent"] == "call_wave" and s["score"] == 10
    assert page.locator('[data-testid="btn-call"]').is_disabled()
    page.locator('[data-testid="btn-pause"]').click()
    assert snap(page)["status"] == "paused"
    assert _text(page, "btn-pause") == "继续"
    assert _text(page, "btn-start") == "继续"
    page.locator('[data-testid="btn-start"]').click()  # paused -> resume
    assert snap(page)["status"] == "running"
    load(page, sc(status="gameover", wave=3, lives=0, score=240, phase="wave"))
    assert _text(page, "btn-start") == "重来"
    page.locator('[data-testid="btn-start"]').click()
    s = snap(page)
    assert s["status"] == "running" and s["wave"] == 1 and s["tick"] == 0
    page.locator('[data-testid="btn-restart"]').click()
    assert snap(page)["lastEvent"] == "restart"


def test_keyboard_shortcuts(open_page):
    page, _ = open_page()
    page.locator('[data-testid="btn-start"]').click()
    page.keyboard.press("1")
    assert snap(page)["selectedBuild"] == "bolt"
    page.keyboard.press("4")
    assert snap(page)["selectedBuild"] == "arc"
    page.keyboard.press("Escape")
    assert snap(page)["selectedBuild"] is None
    # select a built tower by clicking it, then u/t/x
    assert call(page, "build", 13, "arc") is True
    _click_plot(page, 13)
    s = snap(page)
    assert s["selectedPlot"] == 13 and s["selectedBuild"] is None
    assert _text(page, "tower-info-name") == "链雷 ARC"
    page.keyboard.press("t")
    assert snap(page)["towers"][0]["policy"] == "last"
    page.keyboard.press("u")
    s = snap(page)
    assert s["towers"][0]["level"] == 2
    assert s["gold"] == 260 - 100 - 85
    page.keyboard.press("x")
    s = snap(page)
    assert s["towers"] == [] and s["gold"] == 260 - 185 + 129
    page.keyboard.press("p")
    assert snap(page)["status"] == "paused"
    page.keyboard.press("p")
    assert snap(page)["status"] == "running"
    page.keyboard.press("r")
    s = snap(page)
    assert s["tick"] == 0 and s["lastEvent"] == "restart" and s["gold"] == 260
    page.keyboard.press("Space")  # prep -> call next wave
    s = snap(page)
    assert s["phase"] == "wave" and s["lastEvent"] == "call_wave"


def test_canvas_click_build_select_upgrade_sell(open_page):
    page, _ = open_page()
    page.locator('[data-testid="btn-start"]').click()
    page.locator('[data-testid="tower-btn-frost"]').click()
    assert snap(page)["selectedBuild"] == "frost"
    assert page.locator('[data-testid="tower-btn-frost"]').get_attribute("aria-pressed") == "true"
    _click_plot(page, 4)
    s = snap(page)
    assert len(s["towers"]) == 1 and s["towers"][0]["type"] == "frost" and s["towers"][0]["plot"] == 4
    assert s["gold"] == 190 and s["selectedBuild"] == "frost"
    assert _text(page, "tower-info-name") == "霜塔 FROST"
    assert _text(page, "tower-info-level") == "建造预览"
    # clicking the built tower selects it
    _click_plot(page, 4)
    s = snap(page)
    assert s["selectedPlot"] == 4 and s["selectedBuild"] is None
    assert _text(page, "tower-info-level") == "Lv.1/3"
    assert "减速 40%" in _text(page, "tower-info-stats")
    assert page.locator('[data-testid="btn-policy"]').is_disabled()
    page.locator('[data-testid="btn-upgrade"]').click()
    s = snap(page)
    assert s["towers"][0]["level"] == 2 and s["gold"] == 130
    assert _text(page, "btn-upgrade") == "升级 $90"
    page.locator('[data-testid="btn-sell"]').click()
    s = snap(page)
    assert s["towers"] == [] and s["selectedPlot"] is None
    assert s["gold"] == 130 + 91  # floor((70+60)*0.7)
    # clicking empty ground clears the build selection
    page.locator('[data-testid="tower-btn-bolt"]').click()
    assert snap(page)["selectedBuild"] == "bolt"
    pt = page.evaluate("() => window.__TIDEFORGE__.tileClientPoint(11, 0)")
    page.mouse.click(pt["x"], pt["y"])
    assert snap(page)["selectedBuild"] is None


def test_tower_info_panel_states(open_page):
    page, _ = open_page()
    page.locator('[data-testid="btn-start"]').click()
    assert _text(page, "tower-info-name") == "未选择"
    for tid in ("btn-upgrade", "btn-sell", "btn-policy"):
        assert page.locator(f'[data-testid="{tid}"]').is_disabled()
    page.locator('[data-testid="tower-btn-bolt"]').click()
    assert _text(page, "tower-info-name") == "弩炮 BOLT"
    assert _text(page, "tower-info-level") == "建造预览"
    stats = _text(page, "tower-info-stats")
    assert "伤害 22" in stats and "射程 150" in stats and "暴击 20%" in stats
    for tid in ("btn-upgrade", "btn-sell", "btn-policy"):
        assert page.locator(f'[data-testid="{tid}"]').is_disabled()
    # frost ignores target policy
    page.locator('[data-testid="tower-btn-frost"]').click()
    _click_plot(page, 4)
    _click_plot(page, 4)
    assert page.locator('[data-testid="btn-policy"]').is_disabled()
    assert page.locator('[data-testid="btn-upgrade"]').is_enabled()
    page.locator('[data-testid="btn-upgrade"]').click()
    assert _text(page, "tower-info-level") == "Lv.2/3"
    page.locator('[data-testid="btn-upgrade"]').click()
    assert _text(page, "tower-info-level") == "Lv.3/3"
    assert _text(page, "btn-upgrade") == "已满级"
    assert page.locator('[data-testid="btn-upgrade"]').is_disabled()
    # arc policy button cycles (fresh scenario: frost upgrades spent the gold)
    load(page, sc(gold=300, wave=1, phase="prep", prepTicks=30))
    page.locator('[data-testid="tower-btn-arc"]').click()
    _click_plot(page, 13)
    _click_plot(page, 13)
    assert page.locator('[data-testid="btn-policy"]').is_enabled()
    assert _text(page, "btn-policy") == "目标: 最前"
    page.locator('[data-testid="btn-policy"]').click()
    assert _text(page, "btn-policy") == "目标: 最后"
    assert snap(page)["towers"][0]["policy"] == "last"


def test_toast_events(open_page):
    page, _ = open_page()
    page.locator('[data-testid="btn-start"]').click()
    page.locator('[data-testid="btn-call"]').click()
    assert page.locator('[data-testid="toast"]').is_visible()
    toast = _text(page, "toast")
    assert "提前开波" in toast and "+10" in toast
    step(page, 20)
    assert page.locator('[data-testid="toast"]').is_hidden()
    # wave clear toast
    load(page, sc(wave=1, phase="wave", tide="low", tick=0, waveStartTick=1, lives=20, gold=260, score=0))
    step(page, 152)
    assert page.locator('[data-testid="toast"]').is_visible()
    toast = _text(page, "toast")
    assert "第 1 波清空" in toast and "+30" in toast
    step(page, 20)
    assert page.locator('[data-testid="toast"]').is_hidden()
    # auto wave start toast (step one tick at a time, as the real-time loop does)
    load(page, sc(wave=1, phase="prep", tick=0, prepTicks=2))
    step(page, 2)
    assert page.locator('[data-testid="toast"]').is_visible()
    toast = _text(page, "toast")
    assert "第 1 波" in toast and "低潮" in toast
    step(page, 1)
    assert snap(page)["lastEvent"] == "spawn"


def test_sound_toggle_persists(open_page):
    page, _ = open_page()
    assert page.locator('[data-testid="btn-sound"]').get_attribute("aria-pressed") == "true"
    assert _text(page, "btn-sound") == "音效 开"
    page.locator('[data-testid="btn-sound"]').click()
    assert page.locator('[data-testid="btn-sound"]').get_attribute("aria-pressed") == "false"
    assert _text(page, "btn-sound") == "音效 关"
    assert page.evaluate("() => window.localStorage.getItem('tideforge.sound')") == "0"
    page.reload(wait_until="load")
    page.wait_for_function("() => window.__TIDEFORGE__ && window.__TIDEFORGE_READY__", timeout=15000)
    assert page.locator('[data-testid="btn-sound"]').get_attribute("aria-pressed") == "false"
    assert _text(page, "btn-sound") == "音效 关"
    page.locator('[data-testid="btn-sound"]').click()
    assert page.evaluate("() => window.localStorage.getItem('tideforge.sound')") == "1"


def test_best_score_shown_in_hud(open_page):
    page, _ = open_page()
    page.locator('[data-testid="btn-start"]').click()
    load(page, sc(
        wave=1, tick=0, waveStartTick=999, score=100,
        towers=[{"plot": 0, "type": "bolt", "level": 1, "cooldown": 0}],
        enemies=[{"id": 1, "type": "crawler", "dist": 60, "hp": 20}],
    ))
    step(page, 1)
    assert _text(page, "hud-score") == "000106"
    assert _text(page, "hud-best") == "000106"
    assert page.evaluate("() => window.localStorage.getItem('tideforge.best')") == "106"
    page.reload(wait_until="load")
    page.wait_for_function("() => window.__TIDEFORGE__ && window.__TIDEFORGE_READY__", timeout=15000)
    assert _text(page, "hud-best") == "000106"
    assert snap(page)["best"] == 106


def test_desktop_layout_1280x720(open_page):
    page, _ = open_page()
    visible = [
        "app", "hud", "hud-wave", "hud-tide", "hud-prep", "hud-gold", "hud-lives",
        "hud-score", "hud-best", "hud-kills", "hud-seed", "stage", "board", "overlay",
        "overlay-title", "overlay-detail", "sidebar", "tower-bar", "tower-btn-bolt",
        "tower-btn-frost", "tower-btn-mortar", "tower-btn-arc", "tower-info",
        "btn-start", "btn-pause", "btn-call", "btn-restart", "btn-sound", "legend",
    ]
    for tid in visible:
        assert page.locator(f'[data-testid="{tid}"]').is_visible(), f"{tid} not visible"
    metrics = page.evaluate(
        "() => ({ sw: document.documentElement.scrollWidth, sh: document.documentElement.scrollHeight,"
        " iw: window.innerWidth, ih: window.innerHeight })"
    )
    assert metrics["sw"] <= metrics["iw"] + 1, metrics
    assert metrics["sh"] <= 720 + 2, metrics
    rect = page.evaluate(
        "() => { const b = document.querySelector('[data-testid=\"board\"]').getBoundingClientRect();"
        " const s = document.querySelector('[data-testid=\"sidebar\"]').getBoundingClientRect();"
        " return { bw: b.width, bh: b.height, br: b.right, bb: b.bottom, sr: s.right, sb: s.bottom }; }"
    )
    assert rect["bw"] >= 860 and rect["bh"] >= 480
    assert rect["br"] <= 1280 and rect["bb"] <= 720
    assert rect["sr"] <= 1280 and rect["sb"] <= 720


def test_mobile_layout_and_tap(open_page):
    page, errors = open_page(viewport=(390, 844), mobile=True)
    metrics = page.evaluate(
        "() => ({ sw: document.documentElement.scrollWidth, bw: document.body.scrollWidth, iw: window.innerWidth })"
    )
    assert metrics["sw"] <= 390 + 1 and metrics["bw"] <= 390 + 1, metrics
    rect = page.evaluate("() => { const r = document.querySelector('[data-testid=\"board\"]').getBoundingClientRect(); return { w: r.width, h: r.height, r: r.right }; }")
    assert rect["w"] >= 330 and rect["r"] <= 390 + 1
    for tid in ("hud", "board", "tower-bar", "tower-btn-bolt", "tower-btn-frost",
                "tower-btn-mortar", "tower-btn-arc", "sidebar", "legend", "btn-start", "btn-call"):
        assert page.locator(f'[data-testid="{tid}"]').is_visible(), f"{tid} not visible on mobile"
    page.locator('[data-testid="btn-start"]').tap()
    assert snap(page)["status"] == "running"
    page.locator('[data-testid="tower-btn-bolt"]').tap()
    assert snap(page)["selectedBuild"] == "bolt"
    pt = page.evaluate("(i) => window.__TIDEFORGE__.plotClientPoint(i)", 0)
    page.touchscreen.tap(pt["x"], pt["y"])
    s = snap(page)
    assert len(s["towers"]) == 1 and s["towers"][0]["type"] == "bolt"
    assert _text(page, "hud-gold") == "200"
    assert errors == []


def test_tokens_applied(open_page):
    page, _ = open_page()
    computed = page.evaluate(
        "() => { const s = getComputedStyle(document.documentElement);"
        " const g = (n) => s.getPropertyValue(n).trim().toLowerCase();"
        " return { ink: g('--c-ink'), ink2: g('--c-ink2'), sea: g('--c-sea'), foam: g('--c-foam'),"
        " amber: g('--c-amber'), ember: g('--c-ember'), ice: g('--c-ice'), violet: g('--c-violet'),"
        " coral: g('--c-coral'), text: g('--c-text'), muted: g('--c-muted'),"
        " font: g('--font-display'), board: g('--board-width'), sidebar: g('--sidebar-width') }; }"
    )
    c = TOKENS["color"]
    assert computed["ink"] == c["ink"].lower()
    assert computed["ink2"] == c["ink2"].lower()
    assert computed["sea"] == c["sea"].lower()
    assert computed["foam"] == c["foam"].lower()
    assert computed["amber"] == c["amber"].lower()
    assert computed["ember"] == c["ember"].lower()
    assert computed["ice"] == c["ice"].lower()
    assert computed["violet"] == c["violet"].lower()
    assert computed["coral"] == c["coral"].lower()
    assert computed["text"] == c["text"].lower()
    assert computed["muted"] == c["muted"].lower()
    assert "bahnschrift" in computed["font"]
    assert computed["board"] == "880px" and computed["sidebar"] == "300px"


def test_text_contrast_wcag_aa(open_page):
    page, _ = open_page()
    c = TOKENS["color"]
    ink, ink2 = hex_rgb(c["ink"]), hex_rgb(c["ink2"])
    pairs = [
        ("body text / ink", c["text"], ink, 7.0),
        ("muted / ink2", c["muted"], ink2, 4.5),
        ("amber / ink", c["amber"], ink, 4.5),
        ("coral / ink", c["coral"], ink, 4.5),
        ("foam / ink", c["foam"], ink, 4.5),
        ("sand / ink2", c["sand"], ink2, 4.5),
    ]
    for name, fg, bg, minimum in pairs:
        ratio = contrast(hex_rgb(fg), bg)
        assert ratio >= minimum, f"{name}: {ratio:.2f} < {minimum}"
    body = page.evaluate(
        "() => { const s = getComputedStyle(document.body); return { color: s.color, bg: s.backgroundColor }; }"
    )
    assert body["color"] == "rgb(234, 246, 244)"  # --c-text #EAF6F4
    assert body["bg"] == "rgb(7, 17, 26)"          # --c-ink #07111A


def test_no_external_resources(open_page, static_server):
    page, errors = open_page()
    resources = page.evaluate(
        "() => performance.getEntriesByType('resource').map((r) => r.name)"
    )
    assert resources, "expected local resources to load"
    assert all(r.startswith(static_server) for r in resources), resources
    assert all(r.startswith(static_server) or r.startswith("data:") for r in resources)
    html = (ROOT / "solution" / "index.html").read_text(encoding="utf-8")
    assert "http://" not in html and "https://" not in html
    assert "<img" not in html and "<audio" not in html and "<video" not in html
    for rel in ("styles.css", "src/engine.js", "src/render.js", "src/main.js", "src/sound.js"):
        text = (ROOT / "solution" / rel).read_text(encoding="utf-8")
        assert "http://" not in text and "https://" not in text, f"external URL in {rel}"
    assert errors == []
