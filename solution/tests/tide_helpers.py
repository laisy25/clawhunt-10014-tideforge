"""Shared helpers for the TIDEFORGE reference test-suite."""
from __future__ import annotations

import colorsys
import io
import json
import subprocess
import sys
from pathlib import Path

from PIL import Image

SOLUTION_ROOT = Path(__file__).resolve().parents[1]
ROOT = SOLUTION_ROOT.parent
DATA = json.loads((ROOT / "materials" / "data" / "game.json").read_text(encoding="utf-8"))
TOKENS = json.loads((ROOT / "materials" / "design" / "tokens.json").read_text(encoding="utf-8"))
TOTAL_ENEMIES = sum(g["count"] for w in DATA["waves"] for g in w["groups"])
WAVE_TIDES = [w["tide"] for w in DATA["waves"]]

# A scenario where the wave never spawns (waveStartTick far in the future) so a
# test can place enemies/towers exactly and step one tick at a time.
BASE_SC = {
    "wave": 1, "phase": "wave", "tide": "low", "tick": 0, "waveStartTick": 999,
    "prepTicks": 0, "gold": 300, "lives": 20, "score": 0,
}


def sc(**over):
    d = dict(BASE_SC)
    d.update(over)
    return d


# Scenario used by visual colour-sampling tests (no towers fire: cooldown 50).
VISUAL_SC = sc(
    wave=1, tide="low", tick=0, waveStartTick=999, gold=300, lives=20, score=0,
    towers=[
        {"plot": 0, "type": "bolt", "level": 1, "cooldown": 50},
        {"plot": 1, "type": "frost", "level": 1, "cooldown": 50},
        {"plot": 5, "type": "mortar", "level": 1, "cooldown": 50},
        {"plot": 7, "type": "arc", "level": 1, "cooldown": 50},
    ],
    enemies=[
        {"id": 1, "type": "crawler", "dist": 300, "hp": 60},
        {"id": 2, "type": "runner", "dist": 600, "hp": 40},
        {"id": 3, "type": "brute", "dist": 900, "hp": 170},
        {"id": 4, "type": "shell", "dist": 1100, "hp": 110},
        {"id": 5, "type": "wisp", "dist": 1300, "hp": 80},
    ],
)

# The scripted mixed strategy that wins the published balance (see tools/balance_sim.mjs).
GOOD_PLAN = [
    ["build", 0, "bolt"], ["build", 1, "bolt"], ["build", 13, "arc"], ["build", 18, "bolt"],
    ["build", 19, "mortar"], ["build", 12, "frost"], ["build", 9, "bolt"], ["build", 11, "arc"],
    ["upgrade", 13], ["upgrade", 18], ["upgrade", 19], ["upgrade", 0], ["upgrade", 1],
    ["upgrade", 11], ["upgrade", 12], ["upgrade", 13], ["upgrade", 18], ["upgrade", 19],
    ["upgrade", 9], ["upgrade", 11], ["upgrade", 12],
]

BOT_JS = r"""
([plan, costs, callEarly]) => {
  const A = window.__TIDEFORGE__;
  A.restart();
  let idx = 0;
  let guard = 0;
  const waves = [];
  let lastWave = 0;
  while (A.snapshot().status === 'running' && guard < 4000) {
    guard += 1;
    let prog = true;
    while (prog && idx < plan.length) {
      prog = false;
      const [kind, plot, type] = plan[idx];
      const s = A.snapshot();
      if (kind === 'build') {
        if (s.gold >= costs[type][0] && !s.towers.some((t) => t.plot === plot) && A.build(plot, type)) {
          idx += 1; prog = true;
        }
      } else {
        const tw = s.towers.find((t) => t.plot === plot);
        if (tw && tw.level < 3) {
          if (s.gold >= costs[tw.type][tw.level] && A.upgrade(plot)) { idx += 1; prog = true; }
        } else if (tw && tw.level >= 3) { idx += 1; prog = true; }
      }
    }
    if (callEarly && A.snapshot().phase === 'prep' && A.snapshot().prepTicks > 0) A.callWave();
    const before = A.snapshot();
    A.stepTicks(1);
    const after = A.snapshot();
    if (after.wave !== before.wave && after.status === 'running') {
      waves.push({ wave: before.wave, tick: after.tick, lives: after.lives, gold: after.gold });
    }
  }
  return { final: A.snapshot(), planDone: idx, waves };
}
"""


def snap(page):
    return page.evaluate("() => window.__TIDEFORGE__.snapshot()")


def load(page, scenario):
    return page.evaluate("(sc) => window.__TIDEFORGE__.loadScenario(sc)", scenario)


def step(page, n=1):
    return page.evaluate("(n) => window.__TIDEFORGE__.stepTicks(n)", n)


def call(page, method, *args):
    return page.evaluate("([m, a]) => window.__TIDEFORGE__[m](...a)", [method, list(args)])


def run_bot(page, plan, call_early=True):
    costs = {t: [lv["cost"] for lv in d["levels"]] for t, d in DATA["towers"].items()}
    return page.evaluate(BOT_JS, [plan, costs, call_early])


def screenshot_image(page):
    return Image.open(io.BytesIO(page.screenshot())).convert("RGB")


def pixels(img):
    fn = getattr(img, "get_flattened_data", None)
    return list(fn()) if fn else list(img.getdata())


def board_rect(page):
    return page.evaluate(
        "() => { const r = document.querySelector('[data-testid=\"board\"]').getBoundingClientRect();"
        " return { left: r.left, top: r.top, width: r.width, height: r.height }; }"
    )


def pixel_at(img, rect, lx, ly):
    sx = rect["left"] + lx * rect["width"] / 960.0
    sy = rect["top"] + ly * rect["height"] / 540.0
    return img.getpixel((int(round(sx)), int(round(sy))))


def hsv(rgb):
    r, g, b = [c / 255.0 for c in rgb]
    h, s, v = colorsys.rgb_to_hsv(r, g, b)
    return round(h * 360.0, 1), round(s, 2), round(v, 2)


def assert_hue(rgb, name, h_lo, h_hi, s_min, v_min):
    h, s, v = hsv(rgb)
    ok = s >= s_min and v >= v_min and (h_lo <= h <= h_hi)
    assert ok, f"{name}: rgb={rgb} hsv=({h},{s},{v}) 期望 hue∈[{h_lo},{h_hi}] S≥{s_min} V≥{v_min}"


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


def hex_rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def run_hidden(args, cwd=None, timeout=180):
    """Run a subprocess without ever showing a console window on Windows."""
    kwargs = {"cwd": str(cwd) if cwd else None, "capture_output": True, "text": True,
              "encoding": "utf-8", "errors": "replace", "timeout": timeout}
    if sys.platform == "win32":
        si = subprocess.STARTUPINFO()
        si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        si.wShowWindow = 0
        kwargs["creationflags"] = 0x00000200 | 0x08000000  # CREATE_NEW_PROCESS_GROUP | CREATE_NO_WINDOW
        kwargs["startupinfo"] = si
    return subprocess.run([str(a) for a in args], **kwargs)
