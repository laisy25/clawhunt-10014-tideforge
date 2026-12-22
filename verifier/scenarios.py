"""Scenarios for the TIDEFORGE verifier.

- SCENARIOS: 18 deterministic oracle-parity scenarios (loadScenario + actions +
  tick-by-tick snapshot comparison against verifier/oracle.py).
- REFERENCE_PLAN: the scripted mixed strategy that wins the published balance
  (kept in sync with solution/tools/balance_sim.mjs); B10 plays it in the
  browser, B11 also plays it through the oracle and compares final snapshots.
"""
from __future__ import annotations

BASE = {
    "wave": 1, "phase": "wave", "tide": "low", "tick": 0, "waveStartTick": 999,
    "prepTicks": 0, "gold": 300, "lives": 20, "score": 0,
}


def sc(**over):
    d = dict(BASE)
    d.update(over)
    return d


SCENARIOS = [
    # 1. prep countdown -> auto wave start -> spawns -> movement -> first leak
    {"name": "s01_wave1_prep_auto", "ticks": 90,
     "sc": {"wave": 1, "phase": "prep", "tick": 0, "prepTicks": 5, "gold": 260, "lives": 20, "score": 0},
     "actions": []},
    # 2. early call: +10 score, no gold, spawns from tick+1 on the high path
    {"name": "s02_early_call", "ticks": 60,
     "sc": {"wave": 2, "phase": "prep", "tick": 0, "prepTicks": 25, "gold": 260, "lives": 20, "score": 50},
     "actions": [{"at": 0, "method": "callWave", "args": []}]},
    # 3. bolt crit (seed 7 -> crit)
    {"name": "s03_bolt_crit", "ticks": 3,
     "sc": sc(seed=7, towers=[{"plot": 0, "type": "bolt", "level": 1, "cooldown": 0}],
              enemies=[{"id": 1, "type": "boss", "dist": 60, "hp": 500, "maxHp": 500}]),
     "actions": []},
    # 4. bolt no-crit (seed 1 -> no crit)
    {"name": "s04_bolt_no_crit", "ticks": 3,
     "sc": sc(seed=1, towers=[{"plot": 0, "type": "bolt", "level": 1, "cooldown": 0}],
              enemies=[{"id": 1, "type": "boss", "dist": 60, "hp": 500, "maxHp": 500}]),
     "actions": []},
    # 5. all four targeting policies + arc chain + mortar splash on both routes
    {"name": "s05_target_policies", "ticks": 6,
     "sc": sc(towers=[
         {"plot": 0, "type": "bolt", "level": 1, "cooldown": 0, "policy": "first"},
         {"plot": 1, "type": "bolt", "level": 1, "cooldown": 0, "policy": "last"},
         {"plot": 13, "type": "arc", "level": 2, "cooldown": 0, "policy": "strongest"},
         {"plot": 18, "type": "mortar", "level": 1, "cooldown": 0, "policy": "weakest"},
     ], enemies=[
         {"id": 1, "type": "runner", "dist": 60, "hp": 20},
         {"id": 2, "type": "brute", "dist": 190, "hp": 170},
         {"id": 3, "type": "crawler", "dist": 900, "hp": 60},
         {"id": 4, "type": "crawler", "dist": 1000, "hp": 60},
         {"id": 5, "type": "brute", "dist": 1700, "hp": 170},
     ]),
     "actions": []},
    # 6. mortar splash radius + armor
    {"name": "s06_mortar_splash", "ticks": 3,
     "sc": sc(towers=[{"plot": 0, "type": "mortar", "level": 1, "cooldown": 0}],
              enemies=[
                  {"id": 1, "type": "brute", "dist": 60, "hp": 170},
                  {"id": 2, "type": "crawler", "dist": 80, "hp": 60},
                  {"id": 3, "type": "shell", "dist": 190, "hp": 110},
              ]),
     "actions": []},
    # 7. arc chain: 3 targets, falloff 0.6, armor on wisp, 4th enemy untouched
    {"name": "s07_arc_chain", "ticks": 3,
     "sc": sc(towers=[{"plot": 0, "type": "arc", "level": 1, "cooldown": 0}],
              enemies=[
                  {"id": 1, "type": "crawler", "dist": 100, "hp": 60},
                  {"id": 2, "type": "crawler", "dist": 130, "hp": 60},
                  {"id": 3, "type": "wisp", "dist": 160, "hp": 80},
                  {"id": 4, "type": "crawler", "dist": 180, "hp": 60},
              ]),
     "actions": []},
    # 8. frost slow: apply, decay, refresh on second pulse, slow-immune wisp
    {"name": "s08_slow_decay", "ticks": 40,
     "sc": sc(towers=[{"plot": 5, "type": "frost", "level": 1, "cooldown": 0}],
              enemies=[
                  {"id": 1, "type": "brute", "dist": 560, "hp": 170},
                  {"id": 2, "type": "wisp", "dist": 600, "hp": 80},
              ]),
     "actions": []},
    # 9. armor floor: frost 6 vs armor 10 -> 1; arc 30 vs 10 -> 20; mortar 40 vs 10 -> 30
    {"name": "s09_armor_floor", "ticks": 4,
     "sc": sc(towers=[
         {"plot": 4, "type": "frost", "level": 1, "cooldown": 0},
         {"plot": 0, "type": "arc", "level": 1, "cooldown": 0},
         {"plot": 18, "type": "mortar", "level": 1, "cooldown": 0},
     ], enemies=[
         {"id": 1, "type": "shell", "dist": 560, "hp": 110},
         {"id": 2, "type": "shell", "dist": 60, "hp": 110},
         {"id": 3, "type": "shell", "dist": 1700, "hp": 110},
     ]),
     "actions": []},
    # 10. high tide: tide plots 15/16 submerged & frozen; anchors fire; high path
    {"name": "s10_tide_high_submerge", "ticks": 20,
     "sc": sc(wave=4, tide="high", waveStartTick=999, towers=[
         {"plot": 12, "type": "frost", "level": 1, "cooldown": 0},
         {"plot": 13, "type": "arc", "level": 2, "cooldown": 0},
         {"plot": 15, "type": "mortar", "level": 1, "cooldown": 0},
         {"plot": 16, "type": "arc", "level": 1, "cooldown": 0},
         {"plot": 18, "type": "bolt", "level": 2, "cooldown": 0},
         {"plot": 19, "type": "mortar", "level": 2, "cooldown": 0},
     ], enemies=[
         {"id": 1, "type": "runner", "dist": 300},
         {"id": 2, "type": "shell", "dist": 640},
         {"id": 3, "type": "wisp", "dist": 900},
         {"id": 4, "type": "runner", "dist": 1080},
         {"id": 5, "type": "shell", "dist": 1200},
     ]),
     "actions": []},
    # 11. low tide: tide plots 14-17 are active and fire on the low path
    {"name": "s11_low_tide_tide_plots", "ticks": 20,
     "sc": sc(wave=3, tide="low", waveStartTick=999, towers=[
         {"plot": 14, "type": "mortar", "level": 1, "cooldown": 0},
         {"plot": 15, "type": "arc", "level": 1, "cooldown": 0},
         {"plot": 16, "type": "arc", "level": 1, "cooldown": 0},
         {"plot": 17, "type": "frost", "level": 1, "cooldown": 0},
     ], enemies=[
         {"id": 1, "type": "crawler", "dist": 1120, "hp": 60},
         {"id": 2, "type": "brute", "dist": 1180, "hp": 170},
         {"id": 3, "type": "wisp", "dist": 1250, "hp": 80},
         {"id": 4, "type": "crawler", "dist": 1400, "hp": 60},
         {"id": 5, "type": "brute", "dist": 1600, "hp": 170},
     ]),
     "actions": []},
    # 12. full wave 1 leaks -> wave clear (+30/+30) -> tide switches to high -> prep
    {"name": "s12_wave_clear_tide_switch", "ticks": 165,
     "sc": {"wave": 1, "phase": "wave", "tide": "low", "tick": 0, "waveStartTick": 1,
            "lives": 20, "gold": 260, "score": 0},
     "actions": []},
    # 13. auto prep countdown -> wave 2 high starts at tick 9, spawns at tick 9/19
    {"name": "s13_auto_prep_then_wave", "ticks": 24,
     "sc": {"wave": 2, "phase": "prep", "tick": 0, "prepTicks": 8, "gold": 260, "lives": 20, "score": 0},
     "actions": []},
    # 14. boss leak (20) -> immediate gameover, further ticks are no-ops
    {"name": "s14_boss_leak_gameover", "ticks": 4,
     "sc": {"wave": 6, "phase": "wave", "tide": "high", "tick": 0, "waveStartTick": 999,
            "lives": 20, "gold": 260, "score": 100,
            "enemies": [{"id": 1, "type": "boss", "dist": 1315, "hp": 575, "maxHp": 575}]},
     "actions": []},
    # 15. economy actions: build/upgrade/max/sell/policy/callWave
    {"name": "s15_actions_economy", "ticks": 12,
     "sc": {"wave": 1, "phase": "prep", "tide": "low", "tick": 0, "prepTicks": 30,
            "gold": 500, "lives": 20, "score": 0},
     "actions": [
         {"at": 0, "method": "build", "args": [0, "bolt"]},
         {"at": 0, "method": "build", "args": [1, "frost"]},
         {"at": 0, "method": "build", "args": [13, "arc"]},
         {"at": 0, "method": "build", "args": [14, "bolt"]},
         {"at": 0, "method": "upgrade", "args": [0]},
         {"at": 0, "method": "upgrade", "args": [0]},
         {"at": 0, "method": "upgrade", "args": [0]},
         {"at": 0, "method": "sell", "args": [1]},
         {"at": 0, "method": "setPolicy", "args": [13, "weakest"]},
         {"at": 0, "method": "upgrade", "args": [13]},
         {"at": 0, "method": "callWave", "args": []},
     ]},
    # 16. high tide rejects tide-plot builds; normal plot builds; policy; callWave
    {"name": "s16_high_tide_build_reject", "ticks": 15,
     "sc": {"wave": 2, "phase": "prep", "tide": "high", "tick": 0, "prepTicks": 20,
            "gold": 500, "lives": 20, "score": 0},
     "actions": [
         {"at": 0, "method": "build", "args": [14, "bolt"]},
         {"at": 0, "method": "build", "args": [15, "mortar"]},
         {"at": 0, "method": "build", "args": [13, "arc"]},
         {"at": 0, "method": "upgrade", "args": [13]},
         {"at": 0, "method": "setPolicy", "args": [13, "last"]},
         {"at": 0, "method": "callWave", "args": []},
     ]},
    # 17. wave 5 low tide: mixed towers vs a mixed column of 11 enemies
    {"name": "s17_wave5_mixed", "ticks": 50,
     "sc": sc(wave=5, tide="low", waveStartTick=999, gold=120, lives=20, score=300, towers=[
         {"plot": 0, "type": "bolt", "level": 2},
         {"plot": 1, "type": "bolt", "level": 2},
         {"plot": 4, "type": "frost", "level": 1},
         {"plot": 5, "type": "mortar", "level": 2},
         {"plot": 7, "type": "arc", "level": 1},
         {"plot": 12, "type": "frost", "level": 2},
         {"plot": 13, "type": "arc", "level": 2},
         {"plot": 18, "type": "bolt", "level": 2},
         {"plot": 19, "type": "mortar", "level": 2},
     ], enemies=[
         {"id": 1, "type": "crawler", "dist": 300},
         {"id": 2, "type": "runner", "dist": 420},
         {"id": 3, "type": "brute", "dist": 560},
         {"id": 4, "type": "shell", "dist": 700},
         {"id": 5, "type": "crawler", "dist": 840},
         {"id": 6, "type": "wisp", "dist": 960},
         {"id": 7, "type": "brute", "dist": 1080},
         {"id": 8, "type": "crawler", "dist": 1200},
         {"id": 9, "type": "runner", "dist": 1350},
         {"id": 10, "type": "wisp", "dist": 1500},
         {"id": 11, "type": "shell", "dist": 1650},
     ]),
     "actions": []},
    # 18. wave 6 high tide: boss + escorts vs high-tide anchors
    {"name": "s18_wave6_boss_mixed", "ticks": 80,
     "sc": sc(wave=6, tide="high", waveStartTick=999, gold=60, lives=20, score=500, towers=[
         {"plot": 9, "type": "bolt", "level": 1},
         {"plot": 11, "type": "arc", "level": 1},
         {"plot": 12, "type": "frost", "level": 1},
         {"plot": 13, "type": "arc", "level": 2},
         {"plot": 18, "type": "bolt", "level": 2},
         {"plot": 19, "type": "mortar", "level": 2},
     ], enemies=[
         {"id": 1, "type": "boss", "dist": 400},
         {"id": 2, "type": "crawler", "dist": 600},
         {"id": 3, "type": "runner", "dist": 700},
         {"id": 4, "type": "shell", "dist": 800},
         {"id": 5, "type": "wisp", "dist": 900},
         {"id": 6, "type": "crawler", "dist": 1000},
         {"id": 7, "type": "runner", "dist": 1100},
         {"id": 8, "type": "wisp", "dist": 1200},
         {"id": 9, "type": "shell", "dist": 1250},
     ]),
     "actions": []},
]

# Low-route-only defence (ignores the high-tide channel): must lose at wave 6.
LOW_ONLY_PLAN = [
    ["build", 0, "bolt"], ["build", 1, "bolt"], ["build", 4, "frost"], ["build", 5, "mortar"],
    ["build", 7, "arc"], ["build", 6, "mortar"], ["build", 3, "bolt"], ["build", 8, "bolt"],
    ["upgrade", 5], ["upgrade", 7], ["upgrade", 0], ["upgrade", 1], ["upgrade", 4],
    ["upgrade", 6], ["upgrade", 3], ["upgrade", 8], ["upgrade", 5], ["upgrade", 7],
]

# Scripted mixed strategy (mirrors solution/tools/balance_sim.mjs GOOD_PLAN).
REFERENCE_PLAN = [
    ["build", 0, "bolt"], ["build", 1, "bolt"], ["build", 13, "arc"], ["build", 18, "bolt"],
    ["build", 19, "mortar"], ["build", 12, "frost"], ["build", 9, "bolt"], ["build", 11, "arc"],
    ["upgrade", 13], ["upgrade", 18], ["upgrade", 19], ["upgrade", 0], ["upgrade", 1],
    ["upgrade", 11], ["upgrade", 12], ["upgrade", 13], ["upgrade", 18], ["upgrade", 19],
    ["upgrade", 9], ["upgrade", 11], ["upgrade", 12],
]

# Same bot as solution/tests/tide_helpers.py BOT_JS; returns final snapshot + progress.
BOT_JS = r"""
([plan, costs, callEarly]) => {
  const A = window.__TIDEFORGE__;
  A.restart();
  let idx = 0;
  let guard = 0;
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
    A.stepTicks(1);
  }
  return { final: A.snapshot(), planDone: idx };
}
"""


def run_oracle_plan(oracle_cls, data, plan, call_early=True):
    """Play the scripted plan through the Python oracle (mirrors BOT_JS)."""
    o = oracle_cls(data, seed=data["defaultSeed"])
    o.start()
    costs = {t: [lv["cost"] for lv in d["levels"]] for t, d in data["towers"].items()}
    idx = 0
    guard = 0
    while o.status == "running" and guard < 4000:
        guard += 1
        prog = True
        while prog and idx < len(plan):
            prog = False
            entry = plan[idx]
            kind, plot = entry[0], entry[1]
            type_ = entry[2] if len(entry) > 2 else None
            s = o.snapshot()
            if kind == "build":
                if s["gold"] >= costs[type_][0] and not any(t["plot"] == plot for t in s["towers"]) and o.build(plot, type_):
                    idx += 1
                    prog = True
            else:
                tw = next((t for t in s["towers"] if t["plot"] == plot), None)
                if tw and tw["level"] < 3:
                    if s["gold"] >= costs[tw["type"]][tw["level"]] and o.upgrade(plot):
                        idx += 1
                        prog = True
                elif tw and tw["level"] >= 3:
                    idx += 1
                    prog = True
        if call_early and o.phase == "prep" and o.prep_ticks > 0:
            o.call_wave()
        o.step_tick()
    return o.snapshot(), idx


_ORACLE_METHOD = {"callWave": "call_wave", "setPolicy": "set_policy", "build": "build",
                  "upgrade": "upgrade", "sell": "sell", "start": "start", "restart": "restart"}


def run_oracle_scenario(oracle_cls, data, entry):
    """Replay one scenario in the oracle; returns list of snapshots (one per tick)."""
    o = oracle_cls(data, seed=data["defaultSeed"])
    o.start()
    scenario = dict(entry["sc"])
    scenario.setdefault("seed", data["defaultSeed"])
    o.load_scenario(scenario)
    snapshots = []
    actions = sorted(entry.get("actions") or [], key=lambda a: a.get("at", 0))
    ai = 0
    for _ in range(entry["ticks"]):
        while ai < len(actions) and actions[ai].get("at", 0) <= o.tick:
            act = actions[ai]
            getattr(o, _ORACLE_METHOD.get(act["method"], act["method"]))(*act.get("args", []))
            ai += 1
        o.step_tick()
        snapshots.append(o.snapshot())
    return snapshots
