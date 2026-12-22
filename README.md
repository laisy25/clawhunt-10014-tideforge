# TIDEFORGE · 潮铸防线 —— 塔防类 Visual Coding 网页游戏（专家）· 出题交付包

> **ClawHunt #10014** ｜ 客户代发「数据采集试点」B1 Visual Coding 造题单 ｜ 场景：塔防 ｜ 难度：专家
> 客户侧子项编号 **#01087**（平台题号 **#10014**；仓库名沿用平台题号 `clawhunt-10014-tideforge`）
> **一句话选题**：在 16×9 潮汐棋盘上实现「低潮礁道 / 高潮海道」双路径塔防——4 种可升级塔、6 类敌人（护甲/免疫减速/Boss）、6 波数据驱动波次、潮汐台淹没、目标策略、提前开波与确定性 tick 引擎，配 5 张参考图、是/否 rubric、独立 Python oracle、变异体与全部实跑证据。
> **交付坐标**：https://github.com/laisy25/clawhunt-10014-tideforge（公开）

本仓库是**一道完整题目**（不是业务系统）：原始需求（三轮委托演进）+ 输入素材（参考图/数据/token/规格）+ 参考成品（可运行代码 + 构建说明）+ 验收 rubric（视觉/功能/定量/合规，全是/否判据）+ 独立 verifier + 全部实跑证据。

## 1. 四部分在哪里

| 题目要求的部分 | 交付物 | 说明 |
| --- | --- | --- |
| ① 原始需求（像真实委托，可含多轮演进） | `task/feedback/round-1.md`、`round-2.md`、`round-3.md`；`task/TASK.md` | 三轮客户口吻委托/试玩/QA 反馈（R1 基础塔防 → R2 潮汐双路径+链雷+Boss+数据外置 → R3 设计定稿+移动端+验收契约）；`TASK.md` 是最终契约（§5 逐 tick 规则、§6 DOM/HUD 契约、§7 验收） |
| ② 输入素材（参考图/设计稿/数据/文档） | `materials/`：`reference/ref-01..05-*.png`、`data/game.json`、`design/tokens.json`、`design/VISUAL_SPEC.md`、`render_reference.py`、`SHA256SUMS` | 5 张参考图（READY/低潮/高潮/VICTORY/移动端）、20 塔位 + 双路径 + 6 波数据、设计 token、视觉规格；全部原创 |
| ③ 参考成品（可运行完整代码 + 构建说明） | `solution/`：`index.html`、`styles.css`、`src/{engine,render,sound,main}.js`、`data/`、`design/`、`tests/`（63 条）、`tools/balance_sim.mjs`、`README.md` | 零构建、零外网、零第三方运行时；`python -m http.server` 即玩；63 条 Playwright/pytest 全绿；`?test=1` 手动步进 + `window.__TIDEFORGE__` 钩子 |
| ④ 验收 rubric（视觉/功能/定量，是/否） | `docs/RUBRIC.md`（30 条、V26/F44/Q20/S10）、`docs/BLOCKING_CRITERIA.md`（7 条闸门）、`verifier/`（30 项自动检查 + 独立 oracle + 12 变异体） | 全部是/否；每条给出权重、verifier 检查项、判定方法、反例 |

**评审侧/解题侧区分**：正式发题时向解题者提供 `task/` + `materials/`（`TASK.md` 自洽，不依赖 verifier 源码）；`solution/`、`verifier/`、`evidence/` 留在出题/复核侧。需求逐条追踪见 `docs/TRACEABILITY.md`（R1-01..R3-08 共 25 条 → rubric → verifier → pytest）。

## 2. 快速开始

```bash
# ① 玩参考成品（零构建；需 HTTP 静态服务以读取 data/game.json）
cd solution && python -m http.server 8000
#   → http://127.0.0.1:8000/index.html          （?seed=777 指定种子；?test=1 手动步进）

# ② 参考成品测试（63 条）
cd solution && pip install -r requirements.txt && python -m playwright install chromium && python -m pytest -q

# ③ 独立验收器（参考解应为 100/100 · resolved）
python verifier/run_verifier.py --submission solution --out evidence/verifier-reference.json

# ④ 变异体（12 个定点缺陷 + 空提交；约 8–12 分钟；全部应被捕获）
python verifier/mutants/apply_mutants.py --out evidence/mutants.json

# ⑤ 跨浏览器冒烟（Chromium + Firefox；需 python -m playwright install firefox）
python verifier/cross_browser_smoke.py

# ⑥ 重渲染参考图（固定场景/seed/逻辑 tick；画布区域逐像素可复现）
python materials/render_reference.py

# ⑦ 平衡自检（无浏览器；好打法赢 / 只守低潮输 / 空守输）
cd solution && node tools/balance_sim.mjs

# ⑧ 指纹与去重
python identify.py
python solution/tests/cross_check.py --out evidence/cross-check.txt

# ⑨ 一键校验（环境版本 → pytest → verifier → 平衡 → 指纹 → 去重；追加变异体/跨浏览器）
python verify_all.py --with-browser --out evidence/verify-all.txt
python verify_all.py --with-mutants --out evidence/verify-all-full.txt
```

依赖：Python 3.11+、`pytest`、`playwright`（+ Chromium；跨浏览器另需 Firefox）、`pillow`、Node.js（仅 `balance_sim.mjs`）；本机实测版本见 `docs/SOURCES_AND_LICENSES.md` §5。参考成品本身零依赖。

## 3. 对照平台 5 条验收标准

| # | 验收标准（原文） | 交付物 | 证据 / 一步核验 |
| --- | --- | --- | --- |
| 1 | 一道完整的「塔防·Visual Coding 网页游戏·专家」题：原始需求、输入素材、参考成品、rubric 四部分齐全，放一个目录/仓库 | 本仓库；四部分见 §1 | `README.md` §1；`evidence/INDEX.md`；`git log` |
| 2 | 参考成品能在干净环境启动运行，与原始需求逐条对应，达可交付水准 | `solution/`（零构建原生 Web，`python -m http.server` 即跑）；`TASK.md` §4 R1/R2/R3 → 63 条测试 + 30 项 verifier 逐条覆盖 | `evidence/tests.txt`：`63 passed`；`evidence/verifier-reference.json`：`100/100 · resolved`；`solution/README.md`；三轮委托见 `task/feedback/` |
| 3 | rubric 对视觉、功能、定量结果各有可判定（是/否）的达标条件 | `docs/RUBRIC.md`：30 条是/否（视觉 26 / 功能 44 / 定量 20 / 交付合规 10）；`docs/BLOCKING_CRITERIA.md`：7 条闸门 | 每条判据给出权重、verifier 检查项与判定方法（快照/oracle/换数据/像素采样/几何/对比度）；`evidence/verifier-reference.json` 逐项 `pass/detail` |
| 4 | 附素材来源与授权说明（覆盖训练并允许改写） | `docs/SOURCES_AND_LICENSES.md`、`LICENSE`（MIT）、`LICENSE-DOCS.md`（CC BY 4.0）、`materials/SHA256SUMS` | 全原创/合成、零第三方素材；明确覆盖 AI 训练/评测/改写；`materials/SHA256SUMS` 校验；`evidence/sha256sums.txt` |
| 5 | 属指定场景与题型，不与其他单重复 | `docs/DESIGN_NOTES.md` §1/§2：塔防 + 双路径潮汐 + 潮汐台淹没 + 护甲/减速/溅射/连锁/策略 + 逐 tick oracle 的原创规则组合 | 与既有全栈/性能/安全/部署/贪吃蛇/视频/看板类交付无代码/数据/场景复用；`evidence/cross-check.txt`：与 21 个既有交付逐文件比对 **0 个相同内容文件** |

## 4. 实跑证据一览

| 证据 | 文件 | 关键结果 |
| --- | --- | --- |
| 参考解测试 | `evidence/tests.txt` | `63 passed`（pytest + 无头 Chromium；LF/UTF-8） |
| 参考解验收 | `evidence/verifier-reference.json` / `.txt` | `100/100`，`status=resolved`，30/30；7 条闸门全过 |
| 变异测试 | `evidence/mutants.json` / `mutants.txt` | 12 个缺陷变体全部被指定检查捕获；空提交预检拒绝 |
| 平衡自检 | `evidence/balance.txt` | 混合打法 victory/lives=16/score=993；只守礁道第 6 波失败；空守第 3 波失败 |
| 参考图 | `materials/reference/ref-01..05-*.png`；`evidence/screenshots/` | 1280×720 ×4 + 780×1688（390×844@2x）；`render_reference.py` 重放：画布区域逐像素一致 |
| 参考解截图 | `evidence/screenshots/` | ref 对应场景 + Chromium/Firefox 冒烟截图 |
| 跨浏览器冒烟 | `evidence/cross-browser.txt` | Chromium 与 Firefox 同场景 30 tick 快照一致、0 报错；WebKit 不纳入 |
| 来源/哈希 | `materials/SHA256SUMS`、`evidence/sha256sums.txt` | 覆盖数据/token/参考图/源码/验收器/文档 |
| 指纹/去重 | `evidence/identify.txt`、`evidence/cross-check.txt` | 指纹 64 hex；与 21 个既有交付 0 个相同内容文件 |
| 一键校验 | `evidence/verify-all-full.txt` | 环境版本 + 9 步全流程结果（pytest → verifier → 平衡 → 指纹 → 去重 → 跨浏览器 → 变异体 13/13） |
| 证据索引 | `evidence/INDEX.md` | 验收 1–5 → 检查项 → 命令 → 原始输出 |

## 5. 目录结构

```
clawhunt-10014/
├── README.md                  # 本文件
├── LICENSE / LICENSE-DOCS.md  # 代码 MIT；文档 CC BY 4.0；数据/图 CC0
├── identify.py                # 题包指纹与比对
├── verify_all.py              # 一键校验（环境版本/测试/验收/平衡/指纹/去重/可选变异体与跨浏览器）
├── task/
│   ├── TASK.md                # 解题者任务书（最终契约：规则/DOM/调试钩子/验收）
│   └── feedback/round-1..3.md # 三轮原始委托/反馈（需求演进）
├── materials/                 # 输入素材（给解题者）
│   ├── data/game.json         #   地图/路径/塔位/潮汐台/塔/敌人/波次/规则（权威数据）
│   ├── design/{tokens.json, VISUAL_SPEC.md}
│   ├── reference/ref-01..05-*.png
│   ├── render_reference.py    #   参考图生成（固定场景/seed/逻辑 tick）
│   ├── README.md / SHA256SUMS
├── solution/                  # 参考成品（可运行 + 63 条测试）
│   ├── index.html / styles.css / src/{engine,render,sound,main}.js
│   ├── data/game.json / design/tokens.json
│   ├── tests/ + pytest.ini + requirements.txt + README.md
│   └── tools/balance_sim.mjs
├── verifier/                  # 独立验收器（oracle + 30 项 + 变异体）
│   ├── run_verifier.py / oracle.py / scenarios.py / README.md
│   ├── data/ / custom_data/ / mutants/apply_mutants.py / cross_browser_smoke.py
├── docs/
│   ├── RUBRIC.md              # 30 条是/否 rubric + 30 行机器落点表
│   ├── BLOCKING_CRITERIA.md   # 7 条核心闸门 + 验收流程
│   ├── TRACEABILITY.md        # 25 条需求 R1-01..R3-08 → rubric → verifier → pytest 全量矩阵
│   ├── SOURCES_AND_LICENSES.md
│   └── DESIGN_NOTES.md        # 难度来源/独立性/反作弊/边界
└── evidence/                  # 全部原始运行输出 + INDEX + 截图 + 哈希
```

## 6. 验收怎么判（买家 3 步）

1. `python verifier/run_verifier.py --submission solution --out result.json`（约 40–70 秒）。
2. 看 `result.json`：`status=resolved`（30/30）→ 通过；`gate_failed`（A1/A2/A3/B2/B5/B11/E1 之一失败）→ 按 `checks[].detail` 指出反例、退回；`partial`（仅一般项失败）→ 按 `failed_checks` 与分数决定收/返工。
3. 可选：按 `docs/RUBRIC.md` §1 的「画布采样口径」或人工对照 `materials/reference/ref-02-lowtide.png`、`ref-03-hightide.png` 复核观感。

**通过线**：`resolved` = 30 条全过（100/100）；核心闸门任一失败 → `gate_failed`；其余 → `partial`。参考解 100；12 个变异体均未达标；空提交预检拒绝。

## 7. 范围与边界

- **含**：完整题目四件套；16×9 棋盘 + 双路径 + 20 塔位（4 潮汐台）；4 塔 × 3 级；6 类敌人（护甲/免疫减速/Boss）；6 波数据驱动；目标策略四态；提前开波；确定性引擎与 18 场景 / 602 tick oracle 对拍；换数据重跑；桌面/移动端响应式与键盘/鼠标/触屏；遮罩四态与 toast；best/音效持久化；5 张参考图；63 条测试；30 项 verifier；12 个变异体；跨浏览器冒烟；全部证据。
- **不含**：模型试做/排行榜（本单验收未要求）；真实后端/账号/多人/云存档；音频文件（WebAudio 合成，仅验开关/持久化）；WebKit 与真机测试（Chromium 全量 + Firefox 冒烟）；Linux/macOS 实跑；实时帧率/手感基准。
- **修改边界**：`docs/RUBRIC.md` 权重、`evidence/` 重跑、文档措辞可随复核小改；改动 `task/TASK.md` §5 规则语义、`data/game.json` 内容或验收闸门视为换题，需重新评估。

## 8. 许可

代码 MIT（`LICENSE`）；文档与题目文本 CC BY 4.0（`LICENSE-DOCS.md`）；数据/token/参考图/证据 CC0-1.0。全部覆盖 AI 模型训练、评测与改写加工；详见 `docs/SOURCES_AND_LICENSES.md`。
