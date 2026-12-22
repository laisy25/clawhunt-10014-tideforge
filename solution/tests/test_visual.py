"""Visual tests: canvas palette sampling, tide visuals, selection ring, reference reproducibility."""
from __future__ import annotations

import io
import sys
from pathlib import Path

from PIL import Image

from tide_helpers import (
    DATA, ROOT, assert_hue, board_rect, hsv, load, pixel_at, pixels, sc, screenshot_image,
    snap, step, VISUAL_SC,
)

HIGH_VIS = sc(
    wave=4, tide="high", tick=0, waveStartTick=999, gold=300, lives=20, score=0,
    towers=[
        {"plot": 0, "type": "bolt", "level": 2, "cooldown": 50},
        {"plot": 1, "type": "bolt", "level": 2, "cooldown": 50},
        {"plot": 12, "type": "frost", "level": 1, "cooldown": 50},
        {"plot": 13, "type": "arc", "level": 2, "cooldown": 50},
        {"plot": 15, "type": "mortar", "level": 1, "cooldown": 50},
        {"plot": 16, "type": "arc", "level": 1, "cooldown": 50},
        {"plot": 18, "type": "bolt", "level": 2, "cooldown": 50},
        {"plot": 19, "type": "mortar", "level": 2, "cooldown": 50},
    ],
    enemies=[],
)

# same towers as HIGH_VIS but at low tide (so tide-plot towers are active, not submerged)
LOW_VIS = sc(
    wave=1, tide="low", tick=0, waveStartTick=999, gold=300, lives=20, score=0,
    towers=HIGH_VIS["towers"], enemies=[],
)


def _open(open_page, scenario=None, **kw):
    page, errors = open_page(**kw)
    if scenario is not None:
        load(page, scenario)
    page.wait_for_timeout(120)
    return page, errors


def test_canvas_background_is_dark(open_page):
    page, _ = _open(open_page, VISUAL_SC)
    img = screenshot_image(page)
    rect = board_rect(page)
    rgb = pixel_at(img, rect, 11 * 60 + 30, 0 * 60 + 30)
    h, s, v = hsv(rgb)
    assert v <= 0.22, f"background too bright: {rgb} {hsv(rgb)}"
    assert h >= 190 and s >= 0.4, f"background should be deep sea ink: {rgb} {hsv(rgb)}"


def test_low_tide_path_palette(open_page):
    page, _ = _open(open_page, VISUAL_SC)
    img = screenshot_image(page)
    rect = board_rect(page)
    sand = pixel_at(img, rect, 1 * 60 + 30, 1 * 60 + 30)   # low path, reef road
    teal = pixel_at(img, rect, 4 * 60 + 30, 7 * 60 + 30)   # high path, sea channel
    assert_hue(sand, "low path sand @low tide", 30, 56, 0.30, 0.45)
    assert_hue(teal, "high path teal @low tide", 170, 200, 0.30, 0.35)


def test_high_tide_path_palette(open_page):
    page, _ = _open(open_page, HIGH_VIS)
    img = screenshot_image(page)
    rect = board_rect(page)
    teal = pixel_at(img, rect, 4 * 60 + 30, 7 * 60 + 30)
    sand = pixel_at(img, rect, 1 * 60 + 30, 1 * 60 + 30)
    assert_hue(teal, "high path teal @high tide", 160, 200, 0.30, 0.60)
    _, _, v_sand = hsv(sand)
    assert v_sand <= 0.48, f"low path should dim at high tide: {sand} {hsv(sand)}"
    assert v_sand < hsv(teal)[2], "active high-tide path must be brighter than the inactive low path"


def test_tide_plot_submerged_vs_socket(open_page):
    # low tide: empty tide plot is a dark forge socket
    page, _ = _open(open_page, LOW_VIS)
    img = screenshot_image(page)
    rect = board_rect(page)
    low = pixel_at(img, rect, 9 * 60 + 30 - 11, 6 * 60 + 30 + 11)  # plot 14
    _, _, v_low = hsv(low)
    assert v_low <= 0.25, f"empty tide plot should be dark socket at low tide: {low} {hsv(low)}"
    # high tide: the same plot is submerged (teal water)
    page2, _ = _open(open_page, HIGH_VIS)
    img2 = screenshot_image(page2)
    rect2 = board_rect(page2)
    high = pixel_at(img2, rect2, 9 * 60 + 30 - 11, 6 * 60 + 30 + 11)
    assert_hue(high, "submerged tide plot @high tide", 170, 205, 0.45, 0.35)
    assert hsv(high)[2] > v_low + 0.2


def test_tower_palette(open_page):
    page, _ = _open(open_page, VISUAL_SC)
    img = screenshot_image(page)
    rect = board_rect(page)
    bolt = pixel_at(img, rect, 1 * 60 + 30, 2 * 60 + 30)
    frost = pixel_at(img, rect, 3 * 60 + 30, 2 * 60 + 30)
    mortar = pixel_at(img, rect, 3 * 60 + 30, 5 * 60 + 30)
    arc = pixel_at(img, rect, 5 * 60 + 30, 5 * 60 + 30)
    assert_hue(bolt, "bolt tower amber", 28, 48, 0.55, 0.85)
    assert_hue(frost, "frost tower ice", 178, 200, 0.35, 0.85)
    assert_hue(mortar, "mortar tower ember", 10, 28, 0.55, 0.85)
    assert_hue(arc, "arc tower violet", 245, 272, 0.30, 0.85)


def test_enemy_palette(open_page):
    page, _ = _open(open_page, VISUAL_SC)
    img = screenshot_image(page)
    rect = board_rect(page)
    s = snap(page)
    by_type = {e["type"]: e for e in s["enemies"]}
    assert set(by_type) == {"crawler", "runner", "brute", "shell", "wisp"}
    assert_hue(pixel_at(img, rect, by_type["crawler"]["x"], by_type["crawler"]["y"]), "crawler coral", 345, 360, 0.45, 0.80)
    assert_hue(pixel_at(img, rect, by_type["runner"]["x"], by_type["runner"]["y"]), "runner gold", 35, 56, 0.20, 0.85)
    assert_hue(pixel_at(img, rect, by_type["brute"]["x"], by_type["brute"]["y"]), "brute bronze", 20, 40, 0.45, 0.60)
    assert_hue(pixel_at(img, rect, by_type["shell"]["x"], by_type["shell"]["y"]), "shell steel", 195, 225, 0.15, 0.65)
    assert_hue(pixel_at(img, rect, by_type["wisp"]["x"], by_type["wisp"]["y"]), "wisp pink", 315, 340, 0.25, 0.85)


def test_submerged_tower_is_faded(open_page):
    page, _ = _open(open_page, HIGH_VIS)
    img = screenshot_image(page)
    rect = board_rect(page)
    normal_mortar = pixel_at(img, rect, 10 * 60 + 30, 7 * 60 + 30)  # plot 19 (10,7)
    drowned_mortar = pixel_at(img, rect, 10 * 60 + 30, 6 * 60 + 30)  # plot 15 (10,6) tide plot
    normal_arc = pixel_at(img, rect, 7 * 60 + 30, 5 * 60 + 30)      # plot 13 (7,5)
    drowned_arc = pixel_at(img, rect, 12 * 60 + 30, 6 * 60 + 30)    # plot 16 (12,6) tide plot
    assert hsv(normal_mortar)[2] >= 0.9, hsv(normal_mortar)
    assert hsv(drowned_mortar)[2] <= 0.80, hsv(drowned_mortar)
    assert hsv(normal_arc)[2] >= 0.9, hsv(normal_arc)
    assert hsv(drowned_arc)[2] <= 0.88, hsv(drowned_arc)
    tw = {t["plot"]: t for t in snap(page)["towers"]}
    assert tw[15]["submerged"] is True and tw[16]["submerged"] is True
    assert tw[19]["submerged"] is False and tw[13]["submerged"] is False


def test_tide_visual_change_is_large(open_page):
    page, _ = _open(open_page, LOW_VIS)
    low = screenshot_image(page)
    page2, _ = _open(open_page, HIGH_VIS)
    high = screenshot_image(page2)
    diff = sum(1 for a, b in zip(pixels(low), pixels(high)) if a != b)
    assert diff > 80000, f"tide switch should visibly repaint the map, diff={diff}"
    # an empty tile in row 6 is dry reef at low tide and flooded at high tide
    rect = board_rect(page)
    rect2 = board_rect(page2)
    wl = pixel_at(low, rect, 0 * 60 + 30, 6 * 60 + 30)
    wh = pixel_at(high, rect2, 0 * 60 + 30, 6 * 60 + 30)
    assert hsv(wh)[2] >= hsv(wl)[2] + 0.08, (wl, wh)


def test_selection_ring_is_drawn(open_page):
    page, _ = _open(open_page, VISUAL_SC)
    before = screenshot_image(page)
    call = page.evaluate
    call("() => window.__TIDEFORGE__.select(0)")
    page.wait_for_timeout(80)
    after = screenshot_image(page)
    rect = board_rect(page)
    diffs = []
    for y in range(before.height):
        for x in range(before.width):
            if before.getpixel((x, y)) != after.getpixel((x, y)):
                diffs.append((x, y))
    assert len(diffs) > 100, f"selecting a tower should draw its range ring, diff={len(diffs)}"
    cx = rect["left"] + (1 * 60 + 30) * rect["width"] / 960.0
    cy = rect["top"] + (2 * 60 + 30) * rect["height"] / 540.0
    ring_scale = rect["width"] / 960.0
    on_ring = 0
    near_center = 0
    for x, y in diffs:
        d = ((x - cx) ** 2 + (y - cy) ** 2) ** 0.5
        if abs(d - 150 * ring_scale) <= 6:
            on_ring += 1
        if d <= 26 * ring_scale:
            near_center += 1
    assert on_ring >= 40, f"expected range ring pixels at r=150, got {on_ring}"
    assert near_center >= 20, f"expected selection ring pixels near tower, got {near_center}"


def test_reference_render_is_reproducible(open_page):
    sys.path.insert(0, str(ROOT / "materials"))
    import render_reference as rr  # noqa: E402

    ref_dir = ROOT / "materials" / "reference"

    def canvas_crop(img, rect):
        box = (int(round(rect["left"])), int(round(rect["top"])),
               int(round(rect["left"] + rect["width"])), int(round(rect["top"] + rect["height"])))
        return img.crop(box)

    # ref-02: low tide wave 3
    page, _ = open_page(best=480)
    load(page, rr.LOW_TIDE)
    step(page, 1)
    page.wait_for_timeout(250)
    img = screenshot_image(page)
    ref = Image.open(ref_dir / "ref-02-lowtide.png").convert("RGB")
    rect = board_rect(page)
    assert canvas_crop(img, rect).tobytes() == canvas_crop(ref, rect).tobytes(), "ref-02 canvas region must be pixel-identical"
    diffs = [(a, b) for a, b in zip(pixels(img), pixels(ref)) if a != b]
    assert len(diffs) <= 200, f"ref-02 HUD jitter too large: {len(diffs)} px"
    assert not diffs or max(max(abs(x - y) for x, y in zip(a, b)) for a, b in diffs) <= 4

    # ref-03: high tide wave 4
    page2, _ = open_page(best=480)
    load(page2, rr.HIGH_TIDE)
    step(page2, 1)
    page2.wait_for_timeout(250)
    img2 = screenshot_image(page2)
    ref2 = Image.open(ref_dir / "ref-03-hightide.png").convert("RGB")
    rect2 = board_rect(page2)
    assert canvas_crop(img2, rect2).tobytes() == canvas_crop(ref2, rect2).tobytes(), "ref-03 canvas region must be pixel-identical"
    diffs2 = [(a, b) for a, b in zip(pixels(img2), pixels(ref2)) if a != b]
    assert len(diffs2) <= 200, f"ref-03 HUD jitter too large: {len(diffs2)} px"
