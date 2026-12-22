#!/usr/bin/env python3
"""Mutation testing for the TIDEFORGE verifier.

Each mutant injects one targeted defect into a copy of the reference solution
and runs the full independent verifier against it. A mutant is "caught" when the
verifier does not resolve it and the expected check(s) fail.

    python verifier/mutants/apply_mutants.py --out evidence/mutants.json
    python verifier/mutants/apply_mutants.py --only m_armor

Also runs the "empty submission" case (no index.html -> preflight reject).
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
VERIFIER = HERE.parent
ROOT = VERIFIER.parent
SOLUTION = ROOT / "solution"

MUTANTS = [
    {"id": "m_armor", "file": "src/engine.js", "expect": ["B5"],
     "old": "const dealt = Math.max(1, raw - (def.armor || 0));",
     "new": "const dealt = raw;",
     "desc": "护甲不生效（raw 直接扣血）"},
    {"id": "m_no_crit", "file": "src/engine.js", "expect": ["B5"],
     "old": "if (def.critChance && state.rng() < def.critChance) {",
     "new": "if (false) {",
     "desc": "弩炮永不暴击"},
    {"id": "m_no_slow", "file": "src/engine.js", "expect": ["B5", "B11"],
     "old": "            e.slowPct = Math.max(e.slowPct, stats.slowPct);",
     "new": "            e.slowPct = 0;",
     "desc": "霜塔不再施加减速（slowPct 恒 0，位移与快照均偏离）"},
    {"id": "m_policy_fixed", "file": "src/engine.js", "expect": ["B4"],
     "old": "        let better = false;\n        if (tower.policy === 'last') better = e.dist < best.dist;\n        else if (tower.policy === 'strongest') better = e.hp > best.hp;\n        else if (tower.policy === 'weakest') better = e.hp < best.hp;\n        else better = e.dist > best.dist;",
     "new": "        let better = e.dist > best.dist;",
     "desc": "目标策略退化为 always-first"},
    {"id": "m_tide_static", "file": "src/engine.js", "expect": ["B2", "B11"],
     "old": "        state.phase = 'prep';\n        state.prepTicks = rules.waveGapTicks;\n        state.tide = waves[state.wave - 1].tide;",
     "new": "        state.phase = 'prep';\n        state.prepTicks = rules.waveGapTicks;",
     "desc": "清波后不切下一波潮汐"},
    {"id": "m_submerged_fires", "file": "src/engine.js", "expect": ["B2", "B11"],
     "old": "        if (isSubmerged(p)) continue;",
     "new": "        if (false) continue;",
     "desc": "淹没塔仍开火（冷却也继续衰减）"},
    {"id": "m_build_anywhere", "file": "src/engine.js", "expect": ["B2"],
     "old": "      if (isSubmerged(plot)) return false;",
     "new": "      if (false) return false;",
     "desc": "高潮时仍可在潮汐台建造"},
    {"id": "m_early_call_gold", "file": "src/engine.js", "expect": ["B7", "B11"],
     "old": "      state.score += bonus;\n      if (bonus > 0) updateBest();\n      state.prepTicks = 0;",
     "new": "      state.gold += bonus;\n      if (bonus > 0) updateBest();\n      state.prepTicks = 0;",
     "desc": "提前开波奖励发成金币而不是分数"},
    {"id": "m_sell_refund", "file": "src/engine.js", "expect": ["B3"],
     "old": "      const refund = Math.floor((t.invested * rules.sellRefundPct) / 100);",
     "new": "      const refund = Math.floor(t.invested / 2);",
     "desc": "出售只返还 50%（应为 70%）"},
    {"id": "m_wave_bonus", "file": "src/engine.js", "expect": ["B2", "B11"],
     "old": "        state.score += rules.waveClearBonus;\n        state.gold += rules.waveClearBonus;",
     "new": "        state.score += rules.waveClearBonus;\n        state.gold += 0;",
     "desc": "清波不加金币"},
    {"id": "m_boss_leak", "file": "data/game.json", "expect": ["B7", "B11"],
     "old": "\"leak\": 20", "new": "\"leak\": 1",
     "desc": "潮王漏怪只扣 1 核心（应为 20，直接输）"},
    {"id": "m_hud_gold", "file": "src/main.js", "expect": ["C1"],
     "old": "    els.gold.textContent = String(s.gold);",
     "new": "    els.gold.textContent = '260';",
     "desc": "HUD 金币写死 260、不随状态刷新"},
]


def run_verifier(submission: Path, out: Path, timeout=420):
    cmd = [sys.executable, str(VERIFIER / "run_verifier.py"), "--submission", str(submission), "--out", str(out)]
    kwargs = {"capture_output": True, "text": True, "encoding": "utf-8", "errors": "replace", "timeout": timeout}
    if sys.platform == "win32":
        si = subprocess.STARTUPINFO()
        si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        si.wShowWindow = 0
        kwargs["creationflags"] = 0x00000200 | 0x08000000
        kwargs["startupinfo"] = si
    return subprocess.run(cmd, **kwargs)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "evidence" / "mutants.json"))
    ap.add_argument("--only", nargs="*", default=None)
    ap.add_argument("--keep", action="store_true")
    args = ap.parse_args()

    tmp = Path(tempfile.mkdtemp(prefix="tf-mutants-"))
    records = []
    all_ok = True
    try:
        for m in MUTANTS:
            if args.only and m["id"] not in args.only:
                continue
            t0 = time.time()
            game = tmp / m["id"]
            shutil.copytree(SOLUTION, game)
            target = game / m["file"]
            text = target.read_text(encoding="utf-8")
            count = text.count(m["old"])
            if count != 1:
                print(f"SKIP {m['id']}: mutation anchor count={count} in {m['file']}", flush=True)
                all_ok = False
                records.append({"id": m["id"], "desc": m["desc"], "ok": False, "error": f"anchor count {count}"})
                continue
            target.write_text(text.replace(m["old"], m["new"]), encoding="utf-8")
            res_path = game / "result.json"
            r = run_verifier(game, res_path)
            try:
                rep = json.loads(res_path.read_text(encoding="utf-8"))
            except Exception:
                print(f"FAIL {m['id']}: verifier produced no result (rc={r.returncode}): {(r.stdout or r.stderr)[-300:]}", flush=True)
                all_ok = False
                records.append({"id": m["id"], "desc": m["desc"], "ok": False, "error": "no result.json"})
                continue
            failed = rep.get("failed_checks", [])
            caught = rep.get("status") != "resolved" and all(e in failed for e in m["expect"])
            rec = {
                "id": m["id"], "desc": m["desc"], "file": m["file"],
                "expect": m["expect"], "failed": failed, "status": rep.get("status"),
                "score": rep.get("score"), "gate_failed": rep.get("gate_failed"),
                "caught": caught, "ok": caught, "seconds": round(time.time() - t0, 1),
            }
            records.append(rec)
            all_ok = all_ok and caught
            print(f"{'CAUGHT' if caught else 'MISSED'} {m['id']:18s} score={rep.get('score'):>3}/100 status={rep.get('status'):12s} expect={m['expect']} failed={failed} ({rec['seconds']}s)", flush=True)
            if not args.keep:
                shutil.rmtree(game, ignore_errors=True)

        # empty game submission -> preflight reject
        if not args.only:
            empty = tmp / "empty"
            empty.mkdir()
            res_path = empty / "result.json"
            r = run_verifier(empty, res_path)
            ok = r.returncode == 2 and not res_path.exists()
            records.append({"id": "empty_submission", "desc": "空提交（无 index.html）", "ok": ok,
                            "returncode": r.returncode, "caught": ok, "status": "rejected"})
            all_ok = all_ok and ok
            print(f"{'REJECTED' if ok else 'UNEXPECTED'} empty_submission rc={r.returncode} (preflight: 找不到 index.html)", flush=True)
    finally:
        if not args.keep:
            shutil.rmtree(tmp, ignore_errors=True)

    summary = {
        "task": 10014, "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "mutants": len([r for r in records if r["id"] != "empty_submission"]),
        "caught": sum(1 for r in records if r.get("caught")),
        "all_ok": all_ok, "records": records,
    }
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    lines = ["TIDEFORGE mutation testing (ClawHunt #10014)", ""]
    for rec in records:
        if rec["id"] == "empty_submission":
            lines.append(f"- empty_submission: {'REJECTED (preflight)' if rec['ok'] else 'UNEXPECTED'} rc={rec.get('returncode')}")
        else:
            lines.append(f"- {rec['id']:18s} {'CAUGHT' if rec['ok'] else 'MISSED'}  status={rec.get('status')} score={rec.get('score')}/100 failed={rec.get('failed')} expect={rec.get('expect')} — {rec['desc']}")
    lines.append("")
    lines.append(f"summary: {summary['caught']}/{len(records)} caught; all_ok={all_ok}")
    (out.with_suffix(".txt")).write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print(f"\nwrote {out} and {out.with_suffix('.txt')}")
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
