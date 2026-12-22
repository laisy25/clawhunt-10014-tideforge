"""Engine rule tests — deterministic simulation, economy, tide, combat, waves."""
from __future__ import annotations

import copy
import json

import pytest

from tide_helpers import (
    DATA, GOOD_PLAN, TOTAL_ENEMIES, WAVE_TIDES, call, load, run_bot, sc, snap, step,
)


# ───────────────────────── boot & lifecycle ─────────────────────────
def test_boot_clean_idle(open_page):
    page, errors = open_page()
    s = snap(page)
    assert errors == []
    assert s["status"] == "idle"
    assert s["phase"] == "prep"
    assert s["tick"] == 0
    assert s["wave"] == 1 and s["totalWaves"] == 6
    assert s["tide"] == "low"
    assert s["gold"] == DATA["rules"]["startGold"] == 260
    assert s["lives"] == 20 and s["maxLives"] == 20
    assert s["score"] == 0 and s["best"] == 0
    assert s["towers"] == [] and s["enemies"] == []
    assert page.locator('[data-testid="overlay"]').is_visible()
    assert page.locator('[data-testid="overlay-title"]').inner_text() == "READY"


def test_start_pause_resume_restart(open_page):
    page, errors = open_page()
    call(page, "start")
    s = snap(page)
    assert s["status"] == "running" and s["phase"] == "prep" and s["lastEvent"] == "start"
    assert page.locator('[data-testid="overlay"]').is_hidden()

    call(page, "build", 0, "bolt")
    call(page, "stepTicks", 3)
    assert snap(page)["tick"] == 3

    assert call(page, "setPaused", True) is True
    s = snap(page)
    assert s["status"] == "paused" and s["lastEvent"] == "pause"
    assert step(page, 5) == 0
    assert snap(page)["tick"] == 3
    assert page.locator('[data-testid="overlay-title"]').inner_text() == "PAUSED"
    assert call(page, "build", 1, "bolt") is False  # paused: no building
    assert call(page, "stepTicks", 2) == 0

    assert call(page, "setPaused", False) is True
    assert snap(page)["status"] == "running" and snap(page)["lastEvent"] == "resume"
    assert step(page, 2) == 2
    assert snap(page)["tick"] == 5

    call(page, "restart")
    s = snap(page)
    assert s["status"] == "running" and s["tick"] == 0 and s["lastEvent"] == "restart"
    assert s["gold"] == 260 and s["score"] == 0 and s["towers"] == []
    assert s["prepTicks"] == DATA["rules"]["initialPrepTicks"]
    assert errors == []


def test_seed_from_url(open_page):
    page, _ = open_page(seed=12345)
    assert snap(page)["seed"] == 12345
    assert page.locator('[data-testid="hud-seed"]').inner_text() == "12345"
    page2, _ = open_page(seed=0)
    assert snap(page2)["seed"] == 0
    page3, _ = open_page(seed="not-a-number")
    assert snap(page3)["seed"] == DATA["defaultSeed"]


# ───────────────────────── economy ─────────────────────────
def test_build_costs_follow_data(open_page):
    page, _ = open_page()
    call(page, "start")
    load(page, sc(gold=500, wave=1, phase="prep", prepTicks=30))
    expected = {t: d["levels"][0]["cost"] for t, d in DATA["towers"].items()}
    gold = 500
    for plot, (t, cost) in enumerate(expected.items()):
        assert call(page, "build", plot, t) is True, f"build {t}"
        gold -= cost
        assert snap(page)["gold"] == gold
    towers = snap(page)["towers"]
    assert [t["type"] for t in towers] == ["bolt", "frost", "mortar", "arc"]
    assert all(t["level"] == 1 for t in towers)
    assert gold == 500 - sum(expected.values())


def test_build_rejections(open_page):
    page, _ = open_page()
    call(page, "start")
    load(page, sc(gold=100, wave=1, phase="prep", prepTicks=30))
    assert call(page, "build", 0, "bolt") is True  # 60 -> 40 left
    assert call(page, "build", 0, "bolt") is False  # occupied
    assert call(page, "build", 1, "mortar") is False  # 90 > 40
    assert call(page, "build", 99, "bolt") is False  # bad plot
    assert call(page, "build", 1, "laser") is False  # bad type
    assert snap(page)["gold"] == 40 and len(snap(page)["towers"]) == 1
    # high tide: tide plots are submerged and cannot be built on
    load(page, sc(gold=500, tide="high", wave=2, phase="prep", prepTicks=30))
    assert call(page, "build", 14, "bolt") is False  # tide plot
    assert call(page, "build", 13, "bolt") is True  # normal plot
    # low tide: tide plots become buildable
    load(page, sc(gold=500, tide="low", wave=1, phase="prep", prepTicks=30))
    assert call(page, "build", 14, "bolt") is True
    # cannot build while idle
    page2, _ = open_page()
    assert call(page2, "build", 0, "bolt") is False


def test_upgrade_sell_and_refund(open_page):
    page, _ = open_page()
    call(page, "start")
    load(page, sc(gold=500, wave=1, phase="prep", prepTicks=30))
    assert call(page, "build", 0, "bolt") is True  # -60
    assert call(page, "upgrade", 0) is True  # -50 -> L2
    s = snap(page)
    t = s["towers"][0]
    assert t["level"] == 2 and t["invested"] == 110 and s["gold"] == 390
    assert call(page, "upgrade", 0) is True  # -80 -> L3
    t = snap(page)["towers"][0]
    assert t["level"] == 3 and t["invested"] == 190 and snap(page)["gold"] == 310
    assert call(page, "upgrade", 0) is False  # max level
    assert snap(page)["gold"] == 310
    assert call(page, "upgrade", 5) is False  # no tower
    assert call(page, "sell", 0) == 133  # floor(190 * 70 / 100)
    s = snap(page)
    assert s["gold"] == 443 and s["towers"] == [] and s["selectedPlot"] is None
    assert call(page, "sell", 0) == 0


def test_select_policy_and_frost_exception(open_page):
    page, _ = open_page()
    call(page, "start")
    load(page, sc(gold=500, wave=1, phase="prep", prepTicks=30))
    assert call(page, "build", 13, "arc") is True
    assert call(page, "build", 4, "frost") is True

    def towers():
        return {t["plot"]: t for t in snap(page)["towers"]}

    assert towers()[13]["policy"] == "first"
    assert call(page, "setPolicy", 13, "last") is True
    assert towers()[13]["policy"] == "last"
    assert call(page, "cyclePolicy", 13) == "strongest"
    assert call(page, "cyclePolicy", 13) == "weakest"
    assert call(page, "cyclePolicy", 13) == "first"
    assert call(page, "setPolicy", 13, "random") is False
    assert call(page, "setPolicy", 4, "last") is False  # frost ignores policy
    assert call(page, "cyclePolicy", 4) is None
    assert towers()[4]["policy"] == "first"
    # selection
    assert call(page, "select", 13) == 13
    assert snap(page)["selectedPlot"] == 13 and snap(page)["selectedBuild"] is None
    assert call(page, "selectBuild", "bolt") == "bolt"
    s = snap(page)
    assert s["selectedBuild"] == "bolt" and s["selectedPlot"] is None
    call(page, "deselect")
    assert snap(page)["selectedBuild"] is None and snap(page)["selectedPlot"] is None


# ───────────────────────── targeting & damage ─────────────────────────
def test_targeting_policies(open_page):
    page, _ = open_page()
    call(page, "start")
    enemies = [
        {"id": 1, "type": "runner", "dist": 60, "hp": 20},   # near, fragile
        {"id": 2, "type": "brute", "dist": 190, "hp": 170},  # far, tanky (armor 6)
    ]

    def run(policy):
        load(page, sc(towers=[{"plot": 0, "type": "bolt", "level": 1, "cooldown": 0, "policy": policy}], enemies=enemies))
        step(page, 1)
        return {e["id"]: e for e in snap(page)["enemies"]}

    first = run("first")
    assert first[2]["hp"] < 170 and first[1]["hp"] == 20
    strongest = run("strongest")
    assert strongest[2]["hp"] < 170 and strongest[1]["hp"] == 20
    last = run("last")
    assert 1 not in last and last[2]["hp"] == 170
    weakest = run("weakest")
    assert 1 not in weakest and weakest[2]["hp"] == 170


def test_mortar_splash_and_armor(open_page):
    page, _ = open_page()
    call(page, "start")
    load(page, sc(
        towers=[{"plot": 0, "type": "mortar", "level": 1, "cooldown": 0}],
        enemies=[
            {"id": 1, "type": "brute", "dist": 60, "hp": 170},
            {"id": 2, "type": "crawler", "dist": 80, "hp": 60},
            {"id": 3, "type": "shell", "dist": 190, "hp": 110},
        ],
    ))
    step(page, 1)
    e = {x["id"]: x for x in snap(page)["enemies"]}
    assert e[1]["hp"] == 170 - (40 - 6)  # brute armor 6
    assert e[2]["hp"] == 60 - 40          # crawler inside 70px splash
    assert e[3]["hp"] == 110              # shell 130px away: outside splash


def test_arc_chain_falloff(open_page):
    page, _ = open_page()
    call(page, "start")
    load(page, sc(
        towers=[{"plot": 0, "type": "arc", "level": 1, "cooldown": 0}],
        enemies=[
            {"id": 1, "type": "crawler", "dist": 100, "hp": 60},
            {"id": 2, "type": "crawler", "dist": 130, "hp": 60},
            {"id": 3, "type": "wisp", "dist": 160, "hp": 80},
        ],
    ))
    step(page, 1)
    e = {x["id"]: x for x in snap(page)["enemies"]}
    # primary (max dist, wisp, armor 2): 30-2=28 -> 52; chain 18 -> 42; chain 11 -> 49
    assert e[3]["hp"] == 80 - (30 - 2)
    assert e[2]["hp"] == 60 - 18
    assert e[1]["hp"] == 60 - 11
    assert snap(page)["towers"][0]["cooldown"] == DATA["towers"]["arc"]["levels"][0]["cooldownTicks"]


def test_armor_floor_and_slow_application(open_page):
    page, _ = open_page()
    call(page, "start")
    # frost 6 dmg vs shell armor 10 -> min 1
    load(page, sc(
        towers=[{"plot": 4, "type": "frost", "level": 1, "cooldown": 0}],
        enemies=[{"id": 1, "type": "shell", "dist": 560, "hp": 110}],
    ))
    step(page, 1)
    e = snap(page)["enemies"][0]
    assert e["hp"] == 109 and e["slowPct"] == 40 and e["slowTicks"] == 23
    assert abs(e["dist"] - 570.8) < 1e-6  # 18 * 0.6
    assert snap(page)["towers"][0]["cooldown"] == 20
    # arc 30 dmg vs shell armor 10 -> 20
    load(page, sc(
        towers=[{"plot": 0, "type": "arc", "level": 1, "cooldown": 0}],
        enemies=[{"id": 1, "type": "shell", "dist": 60, "hp": 110}],
    ))
    step(page, 1)
    assert snap(page)["enemies"][0]["hp"] == 90


def test_slow_movement_and_decay(open_page):
    page, _ = open_page()
    call(page, "start")
    load(page, sc(
        towers=[{"plot": 4, "type": "frost", "level": 1, "cooldown": 0}],
        enemies=[{"id": 1, "type": "crawler", "dist": 560, "hp": 60}],
    ))
    step(page, 1)
    e = snap(page)["enemies"][0]
    assert (e["hp"], e["slowPct"], e["slowTicks"]) == (54, 40, 23)
    assert abs(e["dist"] - 573.2) < 1e-6
    step(page, 1)
    e = snap(page)["enemies"][0]
    assert abs(e["dist"] - 586.4) < 1e-6 and e["slowTicks"] == 22
    step(page, 23)  # tick 25: slow has expired
    e = snap(page)["enemies"][0]
    assert e["slowTicks"] == 0 and e["slowPct"] == 0
    assert abs(e["dist"] - 898.8) < 1e-6
    step(page, 1)  # full speed again: +22
    assert abs(snap(page)["enemies"][0]["dist"] - 920.8) < 1e-6


def test_slow_immune_enemies(open_page):
    page, _ = open_page()
    call(page, "start")
    load(page, sc(
        towers=[{"plot": 4, "type": "frost", "level": 1, "cooldown": 0}],
        enemies=[{"id": 1, "type": "wisp", "dist": 560, "hp": 80}],
    ))
    step(page, 1)
    e = snap(page)["enemies"][0]
    assert e["hp"] == 76 and e["slowPct"] == 0 and e["slowTicks"] == 0
    assert abs(e["dist"] - 586.0) < 1e-6  # full speed 26
    # boss is slow-immune too
    load(page, sc(
        wave=6,
        towers=[{"plot": 4, "type": "frost", "level": 1, "cooldown": 0}],
        enemies=[{"id": 1, "type": "boss", "dist": 560, "hp": 575}],
    ))
    step(page, 1)
    e = snap(page)["enemies"][0]
    assert e["hp"] == 574 and e["slowPct"] == 0 and e["slowTicks"] == 0
    assert abs(e["dist"] - 568.0) < 1e-6  # boss speed 8


def test_bolt_crit_is_seeded(open_page):
    page, _ = open_page()
    call(page, "start")
    crits = 0
    for seed in range(1, 101):
        load(page, sc(
            seed=seed,
            wave=1,
            towers=[{"plot": 0, "type": "bolt", "level": 1, "cooldown": 0}],
            enemies=[{"id": 1, "type": "boss", "dist": 60, "hp": 500, "maxHp": 500}],
        ))
        step(page, 1)
        hp = snap(page)["enemies"][0]["hp"]
        assert hp in (484, 462)  # 22-6 or 44-6
        crits += 1 if hp == 462 else 0
    assert 10 <= crits <= 32, f"crit rate out of range: {crits}/100"
    # same seed -> same roll
    outcomes = []
    for _ in range(2):
        load(page, sc(
            seed=777,
            towers=[{"plot": 0, "type": "bolt", "level": 1, "cooldown": 0}],
            enemies=[{"id": 1, "type": "boss", "dist": 60, "hp": 500, "maxHp": 500}],
        ))
        step(page, 1)
        outcomes.append(snap(page)["enemies"][0]["hp"])
    assert outcomes[0] == outcomes[1]


# ───────────────────────── movement, leaks, tide ─────────────────────────
def test_path_lengths_and_leak_timing(open_page):
    page, _ = open_page()
    call(page, "start")
    # high tide: 22 tiles = 1320 px; crawler speed 22 -> leaks on tick 60
    load(page, sc(tide="high", wave=2, enemies=[{"id": 1, "type": "crawler", "dist": 0, "hp": 60}]))
    step(page, 59)
    s = snap(page)
    assert s["lives"] == 20 and len(s["enemies"]) == 1 and abs(s["enemies"][0]["dist"] - 1298) < 1e-6
    step(page, 1)
    s = snap(page)
    assert s["lives"] == 19 and s["leaked"] == 1 and s["enemies"] == [] and s["lastEvent"] == "leak"
    # low tide: 30 tiles = 1800 px; crawler leaks on tick 82
    load(page, sc(tide="low", wave=1, enemies=[{"id": 1, "type": "crawler", "dist": 0, "hp": 60}]))
    step(page, 81)
    s = snap(page)
    assert s["lives"] == 20 and len(s["enemies"]) == 1 and abs(s["enemies"][0]["dist"] - 1782) < 1e-6
    step(page, 1)
    s = snap(page)
    assert s["lives"] == 19 and s["leaked"] == 1 and s["enemies"] == []


def test_boss_leak_ends_run(open_page):
    page, _ = open_page()
    call(page, "start")
    load(page, sc(
        wave=6, tide="high", lives=20,
        enemies=[{"id": 1, "type": "boss", "dist": 1315, "hp": 575, "maxHp": 575}],
    ))
    step(page, 1)
    s = snap(page)
    assert s["status"] == "gameover" and s["lives"] == 0 and s["leaked"] == 1
    assert s["lastEvent"] == "gameover"
    assert step(page, 5) == 0
    assert snap(page)["status"] == "gameover"


def test_high_tide_submerges_tide_plots(open_page):
    page, _ = open_page()
    call(page, "start")
    # high tide: tower on tide plot 15 is submerged, frozen, and does not fire
    load(page, sc(
        wave=2, tide="high", tick=0, waveStartTick=999,
        towers=[
            {"plot": 15, "type": "arc", "level": 1, "cooldown": 0},
            {"plot": 13, "type": "arc", "level": 1, "cooldown": 0},
        ],
        enemies=[{"id": 1, "type": "wisp", "dist": 900, "hp": 80}],
    ))
    s = snap(page)
    tw = {t["plot"]: t for t in s["towers"]}
    assert tw[15]["submerged"] is True and tw[13]["submerged"] is False
    assert s["plots"][15]["submerged"] is True and s["plots"][13]["submerged"] is False
    step(page, 1)
    s = snap(page)
    assert s["enemies"][0]["hp"] == 80  # nothing hit the wisp
    tw = {t["plot"]: t for t in s["towers"]}
    assert tw[15]["cooldown"] == 0  # cooldown frozen while submerged
    # low tide: same tower fires at an enemy in range
    load(page, sc(
        wave=2, tide="low", tick=0, waveStartTick=999,
        towers=[
            {"plot": 15, "type": "arc", "level": 1, "cooldown": 0},
            {"plot": 13, "type": "arc", "level": 1, "cooldown": 0},
        ],
        enemies=[{"id": 1, "type": "wisp", "dist": 1200, "hp": 80}],
    ))
    step(page, 1)
    s = snap(page)
    assert s["enemies"][0]["hp"] == 24  # both arc towers fired: 80 - 28 - 28
    tw = {t["plot"]: t for t in s["towers"]}
    assert tw[15]["submerged"] is False and tw[15]["cooldown"] == 14


# ───────────────────────── waves & early call ─────────────────────────
def test_prep_countdown_starts_wave(open_page):
    page, _ = open_page()
    call(page, "start")
    load(page, sc(wave=1, phase="prep", tick=0, prepTicks=3, waveStartTick=0))
    step(page, 1)
    s = snap(page)
    assert s["phase"] == "prep" and s["prepTicks"] == 2 and s["lastEvent"] is None
    step(page, 1)
    assert snap(page)["prepTicks"] == 1
    step(page, 1)
    s = snap(page)
    assert s["phase"] == "wave" and s["prepTicks"] == 0 and s["waveStartTick"] == 4
    assert s["lastEvent"] == "wave_start"
    step(page, 1)
    s = snap(page)
    assert s["tick"] == 4 and s["lastEvent"] == "spawn"
    assert len(s["enemies"]) == 1 and s["enemies"][0]["type"] == "crawler"
    assert abs(s["enemies"][0]["dist"] - 22) < 1e-6


def test_early_call_scores_no_gold(open_page):
    page, _ = open_page()
    call(page, "start")
    load(page, sc(wave=1, phase="prep", tick=0, prepTicks=25, gold=300, score=100))
    bonus = call(page, "callWave")
    s = snap(page)
    assert bonus == 10
    assert s["score"] == 110 and s["gold"] == 300  # score only, no gold
    assert s["phase"] == "wave" and s["prepTicks"] == 0 and s["waveStartTick"] == 1
    assert s["lastEvent"] == "call_wave"
    step(page, 1)
    s = snap(page)
    assert s["lastEvent"] == "spawn" and abs(s["enemies"][0]["dist"] - 22) < 1e-6
    assert call(page, "callWave") == 0  # already in a wave


def test_wave_clear_bonus_and_tide_switch(open_page):
    page, _ = open_page()
    call(page, "start")
    load(page, sc(wave=1, phase="wave", tide="low", tick=0, waveStartTick=1,
                  lives=20, gold=260, score=0))
    step(page, 151)
    s = snap(page)
    assert s["wave"] == 1 and s["phase"] == "wave" and s["lives"] == 13 and s["leaked"] == 7
    step(page, 1)  # last crawler leaks on tick 152 -> wave clear
    s = snap(page)
    assert s["wave"] == 2 and s["phase"] == "prep" and s["prepTicks"] == 40
    assert s["tide"] == "high" and WAVE_TIDES[1] == "high"
    assert s["lives"] == 12 and s["leaked"] == 8 and s["kills"] == 0
    assert s["gold"] == 260 + 30 and s["score"] == 30
    assert s["lastEvent"] == "wave_clear"
    step(page, 8)
    s = snap(page)
    assert s["phase"] == "prep" and s["prepTicks"] == 32 and s["tide"] == "high"
    step(page, 32)  # tick 192: countdown hits 0, next wave scheduled at tick 193
    s = snap(page)
    assert s["phase"] == "wave" and s["waveStartTick"] == 193 and s["lastEvent"] == "wave_start"
    step(page, 1)
    s = snap(page)
    assert s["lastEvent"] == "spawn" and s["enemies"][0]["type"] == "runner"
    assert abs(s["enemies"][0]["dist"] - 34) < 1e-6


def test_idle_defence_loses(open_page):
    page, _ = open_page()
    call(page, "start")
    done = step(page, 700)
    s = snap(page)
    assert done == 548
    assert s["status"] == "gameover" and s["wave"] == 3 and s["lives"] == 0
    assert s["leaked"] == 20 and s["kills"] == 0 and s["score"] == 60 and s["gold"] == 320
    assert s["lastEvent"] == "gameover"
    assert step(page, 10) == 0
    assert page.locator('[data-testid="overlay-title"]').inner_text() == "DEFEAT"


def test_full_playthrough_victory(open_page):
    page, errors = open_page()
    call(page, "start")
    out = run_bot(page, GOOD_PLAN, call_early=True)
    s = out["final"]
    assert s["status"] == "victory" and s["wave"] == 6 and s["tide"] == "high"
    assert s["lives"] == 16 and s["leaked"] == 3 and s["kills"] == 64
    assert s["kills"] + s["leaked"] == TOTAL_ENEMIES == 67
    assert s["score"] == 993 and s["gold"] == 118 and s["tick"] == 876
    assert s["lastEvent"] == "victory" and s["prepTicks"] == 0
    assert out["planDone"] == 13
    assert len(out["waves"]) == 5  # waves 1..5 clear; wave 6 ends in victory
    assert page.locator('[data-testid="overlay-title"]').inner_text() == "VICTORY"
    detail = page.locator('[data-testid="overlay-detail"]').inner_text()
    assert "993" in detail and "16" in detail
    assert page.locator('[data-testid="hud-score"]').inner_text() == "000993"
    assert page.locator('[data-testid="hud-best"]').inner_text() == "000993"
    assert errors == []


def test_waiting_for_prep_wins_without_early_bonus(open_page):
    page, _ = open_page()
    call(page, "start")
    out = run_bot(page, GOOD_PLAN, call_early=False)
    s = out["final"]
    assert s["status"] == "victory" and s["lives"] == 16
    assert s["score"] == 993 - 6 * DATA["rules"]["earlyCallScore"]  # 6 waves * +10
    assert s["score"] == 933


def test_restart_after_victory(open_page):
    page, _ = open_page()
    call(page, "start")
    run_bot(page, GOOD_PLAN, call_early=True)
    assert snap(page)["status"] == "victory"
    call(page, "restart")
    s = snap(page)
    assert s["status"] == "running" and s["wave"] == 1 and s["tide"] == "low"
    assert s["tick"] == 0 and s["score"] == 0 and s["lives"] == 20 and s["gold"] == 260
    assert s["towers"] == [] and s["enemies"] == []
    assert s["best"] == 993  # best survives restart
    assert page.locator('[data-testid="overlay"]').is_hidden()


# ───────────────────────── determinism & persistence ─────────────────────────
def test_same_seed_same_actions_same_state(open_page):
    def play(page):
        call(page, "start")
        load(page, sc(seed=424242, wave=1, phase="prep", tick=0, prepTicks=20, gold=260, lives=20, score=0))
        call(page, "build", 0, "bolt")
        call(page, "build", 1, "bolt")
        call(page, "build", 13, "arc")
        step(page, 200)
        s = snap(page)
        s.pop("best", None)
        return s

    p1, _ = open_page()
    p2, _ = open_page()
    a = play(p1)
    b = play(p2)
    assert a == b
    assert a["tick"] == 200 and a["wave"] >= 1
    # replay on the same page after restart gives the same state again
    call(p1, "restart")
    c = play(p1)
    assert c == a


def test_best_score_persists(open_page):
    page, _ = open_page()
    call(page, "start")
    load(page, sc(
        wave=1, tick=0, waveStartTick=999, score=100,
        towers=[{"plot": 0, "type": "bolt", "level": 1, "cooldown": 0}],
        enemies=[{"id": 1, "type": "crawler", "dist": 60, "hp": 20}],
    ))
    step(page, 1)
    s = snap(page)
    assert s["kills"] == 1 and s["score"] == 106 and s["best"] == 106
    assert page.evaluate("() => window.localStorage.getItem('tideforge.best')") == "106"
    # loadScenario never lowers best
    load(page, sc(score=50, wave=1, phase="prep", prepTicks=10))
    assert snap(page)["best"] == 106
    page.reload(wait_until="load")
    page.wait_for_function("() => window.__TIDEFORGE__ && window.__TIDEFORGE_READY__", timeout=15000)
    assert snap(page)["best"] == 106
    assert page.locator('[data-testid="hud-best"]').inner_text() == "000106"


def test_data_driven_with_overridden_game_json(open_page):
    custom = copy.deepcopy(DATA)
    custom["rules"]["startGold"] = 333
    custom["rules"]["startLives"] = 9
    custom["rules"]["waveClearBonus"] = 7
    custom["waves"] = custom["waves"][:2]
    custom["towers"]["bolt"]["levels"][0]["cost"] = 45
    custom["enemies"]["crawler"]["hp"] = 30
    page, errors = open_page(data_override=custom)
    s = snap(page)
    assert s["gold"] == 333 and s["lives"] == 9 and s["totalWaves"] == 2
    assert page.locator('[data-testid="hud-gold"]').inner_text() == "333"
    assert page.locator('[data-testid="hud-lives"]').inner_text() == "9"
    assert page.locator('[data-testid="hud-wave"]').inner_text() == "1/2"
    assert page.locator('[data-testid="tower-btn-bolt"] .tb-cost').inner_text() == "$45"
    call(page, "start")
    plan = [
        ["build", 0, "bolt"], ["build", 1, "bolt"], ["build", 13, "arc"],
        ["build", 18, "bolt"], ["build", 19, "mortar"], ["upgrade", 18], ["upgrade", 13], ["upgrade", 19],
    ]
    out = run_bot(page, plan, call_early=True)
    s = out["final"]
    assert s["status"] == "victory" and s["wave"] == 2 and s["totalWaves"] == 2
    assert s["kills"] + s["leaked"] == 17 and s["leaked"] == 0
    assert s["score"] == 233 and s["lives"] == 9
    # 333 start - 375 spent (45+45+100+45+50+90) + 109 bounty + 2*7 clear bonus = 81
    assert s["gold"] == 81
    assert page.locator('[data-testid="hud-wave"]').inner_text() == "2/2"
    assert errors == []


def test_snapshot_schema(open_page):
    page, _ = open_page()
    s = snap(page)
    expected_keys = {
        "version", "status", "phase", "tick", "seed", "wave", "totalWaves", "tide",
        "prepTicks", "waveStartTick", "gold", "lives", "maxLives", "score", "best",
        "kills", "leaked", "nextEnemyId", "selectedPlot", "selectedBuild", "towers",
        "enemies", "plots", "lastEvent",
    }
    assert expected_keys <= set(s.keys())
    assert s["version"] == "1.0"
    assert len(s["plots"]) == len(DATA["map"]["plots"]) == 20
    assert sum(1 for p in s["plots"] if p["tidePlot"]) == len(DATA["map"]["tidePlots"]) == 4
    for i, p in enumerate(s["plots"]):
        assert [p["x"], p["y"]] == DATA["map"]["plots"][i]
        assert p["tower"] is None and p["submerged"] is False
    call(page, "start")
    load(page, sc(
        towers=[{"plot": 0, "type": "bolt", "level": 2}, {"plot": 14, "type": "frost", "level": 1}],
        enemies=[{"id": 5, "type": "crawler", "dist": 300, "hp": 40}, {"id": 2, "type": "runner", "dist": 100, "hp": 20}],
    ))
    s = snap(page)
    assert [t["plot"] for t in s["towers"]] == [0, 14]
    assert set(s["towers"][0].keys()) == {"plot", "type", "level", "policy", "cooldown", "invested", "submerged"}
    assert [e["id"] for e in s["enemies"]] == [2, 5]  # sorted by id
    assert set(s["enemies"][0].keys()) == {"id", "type", "hp", "maxHp", "dist", "x", "y", "slowPct", "slowTicks"}
    assert s["enemies"][0]["maxHp"] == 40  # runner hp * wave1 hpMult
    assert s["plots"][0]["tower"] == "bolt"
    assert s["plots"][14]["tower"] == "frost" and s["plots"][14]["tidePlot"] is True
