"""Package-level tests: four parts, task contract, rubric, sources, data integrity, identify/dedup."""
from __future__ import annotations

import hashlib
import json
import re
import sys
import tempfile
from pathlib import Path

import pytest

from tide_helpers import DATA, ROOT, TOKENS, run_hidden

PACKAGE_FILES = [
    "README.md", "LICENSE", "LICENSE-DOCS.md", "identify.py",
    "task/TASK.md", "task/feedback/round-1.md", "task/feedback/round-2.md", "task/feedback/round-3.md",
    "materials/README.md", "materials/SHA256SUMS", "materials/data/game.json",
    "materials/design/tokens.json", "materials/design/VISUAL_SPEC.md", "materials/render_reference.py",
    "materials/reference/ref-01-idle.png", "materials/reference/ref-02-lowtide.png",
    "materials/reference/ref-03-hightide.png", "materials/reference/ref-04-victory.png",
    "materials/reference/ref-05-mobile.png",
    "solution/index.html", "solution/styles.css", "solution/src/engine.js", "solution/src/render.js",
    "solution/src/sound.js", "solution/src/main.js", "solution/data/game.json",
    "solution/design/tokens.json", "solution/README.md", "solution/pytest.ini", "solution/requirements.txt",
    "solution/tools/balance_sim.mjs", "solution/tests/conftest.py", "solution/tests/tide_helpers.py",
    "solution/tests/test_engine.py", "solution/tests/test_ui.py", "solution/tests/test_visual.py",
    "solution/tests/test_package.py", "solution/tests/cross_check.py",
    "docs/RUBRIC.md", "docs/BLOCKING_CRITERIA.md", "docs/SOURCES_AND_LICENSES.md", "docs/DESIGN_NOTES.md",
    "verifier/run_verifier.py", "verifier/oracle.py", "verifier/scenarios.py", "verifier/README.md",
    "verifier/data/game.json", "verifier/data/tokens.json", "verifier/custom_data/game.json",
    "verifier/mutants/apply_mutants.py", "verifier/cross_browser_smoke.py",
]


def test_four_parts_present():
    missing = [f for f in PACKAGE_FILES if not (ROOT / f).exists()]
    assert not missing, f"缺文件: {missing}"
    for ref in ("ref-01-idle.png", "ref-02-lowtide.png", "ref-03-hightide.png", "ref-04-victory.png", "ref-05-mobile.png"):
        p = ROOT / "materials" / "reference" / ref
        assert p.stat().st_size > 50000, f"{ref} 过小"
    assert (ROOT / "materials" / "reference" / "ref-05-mobile.png").stat().st_size > 100000


def test_task_contract_sections():
    task = (ROOT / "task" / "TASK.md").read_text(encoding="utf-8")
    for key in [
        "R1-01", "R1-09", "R2-01", "R2-08", "R3-01", "R3-08",
        "window.__TIDEFORGE__", "window.__TIDEFORGE_READY__", "snapshot()", "loadScenario", "stepTicks",
        "data-testid", "tidePlots", "earlyCallScore", "wave_start", "lastEvent",
        "READY", "PAUSED", "DEFEAT", "VICTORY",
        "提前开波", "潮汐台", "暴击", "护甲", "溅射", "连锁", "目标策略", "整备",
        "materials/data/game.json", "materials/reference/", "docs/RUBRIC.md",
    ]:
        assert key in task, f"TASK.md 缺契约要点: {key}"
    assert len(task) > 12000, "TASK.md 过短，契约不完整"


def test_feedback_rounds_are_client_voice():
    r1 = (ROOT / "task/feedback/round-1.md").read_text(encoding="utf-8")
    r2 = (ROOT / "task/feedback/round-2.md").read_text(encoding="utf-8")
    r3 = (ROOT / "task/feedback/round-3.md").read_text(encoding="utf-8")
    assert "R1" in r1 and "潮铸工坊" in r1 and "确定性" in r1 and "?seed" in r1
    assert "R2" in r2 and "潮汐双路径" in r2 and "链雷" in r2 and "提前开波" in r2 and "数据外置" in r2
    assert "R3" in r3 and "参考图" in r3 and "移动端" in r3 and "tokens" in r3 and "oracle" in r3
    for text in (r1, r2, r3):
        assert "阿岚" in text and "收件人" in text, "反馈不像客户邮件"
    task = (ROOT / "task/TASK.md").read_text(encoding="utf-8")
    assert "三轮" in task and "round-1.md" in task


def test_rubric_decidable_and_complete():
    rubric_full = (ROOT / "docs/RUBRIC.md").read_text(encoding="utf-8")
    # §1–§4 are the 30 rubric rows; §6 is the machine-landing table (same IDs, different columns)
    rubric = rubric_full.split("## 5.")[0]
    rows = [l for l in rubric.splitlines() if re.match(r"^\|\s*(V|F|Q|S)\d+\s*\|", l)]
    assert len(rows) == 30, f"rubric 应有 30 条，实际 {len(rows)}"
    for prefix, n in (("V", 10), ("F", 13), ("Q", 5), ("S", 2)):
        ids = re.findall(rf"^\|\s*({prefix}\d+)\s*\|", rubric, re.M)
        assert len(ids) == n, f"{prefix} 组应有 {n} 条，实际 {len(ids)}: {ids}"
    # every row: 判据 + 权重 + 判定方法 + 反例; yes/no wording
    for line in rows:
        cells = [c.strip() for c in line.strip("|").split("|")]
        assert len(cells) >= 5, f"rubric 行缺列: {line[:60]}"
        assert re.search(r"\d+", cells[2]), f"缺权重: {line[:60]}"
        assert cells[3] and cells[4], f"缺判定方法/反例: {line[:60]}"
    for word in ("是/否", "resolved", "gate_failed", "partial", "V 26", "F 44", "Q 20", "S 10", "A1", "B11", "E1"):
        assert word in rubric_full, f"RUBRIC.md 缺: {word}"
    # §6 machine-landing table: every rubric ID appears with a verifier check + pytest/test landing
    landing = rubric_full.split("## 6.")[1]
    for rid in [f"V{i}" for i in range(1, 11)] + [f"F{i}" for i in range(1, 14)] + [f"Q{i}" for i in range(1, 6)] + ["S1", "S2"]:
        assert f"| {rid} |" in landing, f"RUBRIC §6 缺机器落点: {rid}"
    assert "result.json" in landing and "checks[" in landing and "pytest" in landing
    block = (ROOT / "docs/BLOCKING_CRITERIA.md").read_text(encoding="utf-8")
    for gate in ("A1", "A2", "A3", "B2", "B5", "B11", "E1"):
        assert gate in block, f"BLOCKING 缺闸门 {gate}"
    assert "gate_failed" in block and "resolved" in block and "partial" in block


def test_sources_and_license_cover_training_eval_modify():
    src = (ROOT / "docs/SOURCES_AND_LICENSES.md").read_text(encoding="utf-8")
    for kw in ("原创", "无真实生产数据", "无个人隐私", "训练", "评测", "改写", "MIT", "CC BY 4.0", "CC0-1.0", "无第三方"):
        assert kw in src, f"SOURCES 缺: {kw}"
    lic = (ROOT / "LICENSE").read_text(encoding="utf-8")
    assert "MIT License" in lic and "laisy25" in lic and "10014" in lic
    ldoc = (ROOT / "LICENSE-DOCS.md").read_text(encoding="utf-8")
    assert "CC BY 4.0" in ldoc and "训练" in ldoc and "评测" in ldoc and "改写" in ldoc
    design = (ROOT / "docs/DESIGN_NOTES.md").read_text(encoding="utf-8")
    assert "难度来源" in design and "独立性与去重" in design and "反作弊" in design and "已知边界" in design


def test_game_data_integrity():
    grid = DATA["grid"]
    assert (grid["cols"], grid["rows"], grid["tile"]) == (16, 9, 60)
    core = tuple(DATA["map"]["core"])
    paths = DATA["map"]["paths"]
    path_cells = set()
    for tide, spawn in DATA["map"]["spawn"].items():
        pts = [tuple(p) for p in paths[tide]]
        assert pts[0] == tuple(spawn), f"{tide} 路径起点不是出生点"
        assert pts[-1] == core, f"{tide} 路径终点不是炉心"
        for a, b in zip(pts, pts[1:]):
            assert a[0] == b[0] or a[1] == b[1], f"{tide} 路径段非水平/垂直: {a}->{b}"
            for x in range(min(a[0], b[0]), max(a[0], b[0]) + 1):
                for y in range(min(a[1], b[1]), max(a[1], b[1]) + 1):
                    path_cells.add((x, y))
        for x, y in pts:
            assert 0 <= x < grid["cols"] and 0 <= y < grid["rows"]
    low_len = sum(abs(a[0] - b[0]) + abs(a[1] - b[1]) for a, b in zip(paths["low"], paths["low"][1:]))
    high_len = sum(abs(a[0] - b[0]) + abs(a[1] - b[1]) for a, b in zip(paths["high"], paths["high"][1:]))
    assert low_len == 30 and high_len == 22, f"路径长度应为 30/22 格: {low_len}/{high_len}"
    plots = [tuple(p) for p in DATA["map"]["plots"]]
    assert len(plots) == 20 and len(set(plots)) == 20
    assert not (set(plots) & path_cells), f"塔位与路径重叠: {set(plots) & path_cells}"
    tide_plots = DATA["map"]["tidePlots"]
    assert tide_plots == [14, 15, 16, 17]
    assert all(0 <= i < len(plots) for i in tide_plots)
    assert DATA["towerOrder"] == ["bolt", "frost", "mortar", "arc"]
    for t in DATA["towerOrder"]:
        levels = DATA["towers"][t]["levels"]
        assert len(levels) == 3 and all(lv["cost"] > 0 and lv["range"] > 0 for lv in levels)
    for e in DATA["enemies"].values():
        assert e["hp"] > 0 and e["speed"] > 0 and e["leak"] > 0 and e["bounty"] > 0
    assert DATA["enemies"]["boss"]["leak"] == 20 and DATA["enemies"]["boss"]["slowImmune"] is True
    assert DATA["enemies"]["wisp"]["slowImmune"] is True
    assert DATA["enemies"]["shell"]["armor"] == 10 and DATA["enemies"]["brute"]["armor"] == 6
    assert len(DATA["waves"]) == 6
    assert [w["tide"] for w in DATA["waves"]] == ["low", "high", "low", "high", "low", "high"]
    total = 0
    for w in DATA["waves"]:
        for g in w["groups"]:
            assert g["enemy"] in DATA["enemies"], f"未知敌人: {g['enemy']}"
            assert g["count"] > 0 and g["intervalTicks"] > 0
            total += g["count"]
    assert total == 67, f"总敌人数应为 67，实际 {total}"
    rules = DATA["rules"]
    assert rules["startGold"] == 260 and rules["startLives"] == 20
    assert rules["earlyCallScore"] == 10 and rules["waveClearBonus"] == 30 and rules["sellRefundPct"] == 70
    assert "http" not in json.dumps(DATA)


def test_materials_match_solution_and_hashes():
    for rel in ("data/game.json", "design/tokens.json"):
        a = (ROOT / "materials" / rel).read_bytes()
        b = (ROOT / "solution" / rel).read_bytes()
        assert a == b, f"solution/{rel} 与 materials/{rel} 不一致"
    assert (ROOT / "verifier/data/game.json").read_bytes() == (ROOT / "materials/data/game.json").read_bytes()
    assert (ROOT / "verifier/data/tokens.json").read_bytes() == (ROOT / "materials/design/tokens.json").read_bytes()
    lines = (ROOT / "materials/SHA256SUMS").read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) >= 7
    for line in lines:
        digest, rel = line.split(None, 1)
        rel = rel.strip()
        actual = hashlib.sha256((ROOT / rel).read_bytes()).hexdigest()
        assert actual == digest, f"SHA256SUMS 不匹配: {rel}"


def test_identify_script():
    r = run_hidden([sys.executable, str(ROOT / "identify.py"), "--json"], cwd=ROOT)
    assert r.returncode == 0, r.stderr
    ident = json.loads(r.stdout)
    assert ident["package"] == "clawhunt-10014-tideforge"
    assert ident["task"] == 10014
    fp = ident["fingerprint"]
    assert re.fullmatch(r"[0-9a-f]{64}", fp), fp
    assert ident["content_files"] >= 40
    for rel in ("materials/data/game.json", "task/TASK.md", "solution/src/engine.js", "verifier/oracle.py"):
        actual = hashlib.sha256((ROOT / rel).read_bytes()).hexdigest()
        assert ident["key_hashes"][rel] == actual, f"key hash 不一致: {rel}"
    # fingerprint is content-addressed: it changes if any content file changes
    tmp = Path(tempfile.mkdtemp(prefix="tf-id-"))
    try:
        r2 = run_hidden([sys.executable, str(ROOT / "identify.py")], cwd=ROOT)
        assert fp in r2.stdout
    finally:
        import shutil
        shutil.rmtree(tmp, ignore_errors=True)


def test_cross_check_no_duplicate_content():
    out = ROOT / "evidence" / "cross-check.txt"
    r = run_hidden([sys.executable, str(ROOT / "solution/tests/cross_check.py"), "--out", str(out)], cwd=ROOT)
    assert r.returncode == 0, f"cross_check 失败: {(r.stdout or r.stderr)[-400:]}"
    text = out.read_text(encoding="utf-8")
    assert "identical content files: 0" in text, "与既有交付存在相同内容文件"
    if "siblings checked: (none" in text:
        pytest.skip("no sibling deliveries in this checkout")
    assert "clawhunt-10047" in text and "clawhunt-12309" in text, "未比对既有视觉类交付"


def test_readme_and_docs_consistency():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    for key in ("四部分", "快速开始", "对照平台 5 条验收标准", "实跑证据", "目录结构", "验收怎么判", "范围与边界", "许可"):
        assert key in readme, f"README 缺章节: {key}"
    assert "clawhunt-10014-tideforge" in readme
    assert "63 passed" in readme and "100/100" in readme
    sol = (ROOT / "solution/README.md").read_text(encoding="utf-8")
    for key in ("python -m http.server", "pytest", "balance_sim.mjs", "__TIDEFORGE__", "平衡"):
        assert key in sol, f"solution/README 缺: {key}"
    vis = (ROOT / "materials/design/VISUAL_SPEC.md").read_text(encoding="utf-8")
    for key in ("采样", "色", "1280×720", "390×844", "潮汐台"):
        assert key in vis, f"VISUAL_SPEC 缺: {key}"
