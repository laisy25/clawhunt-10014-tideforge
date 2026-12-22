# 证据索引（evidence/INDEX）

> 全部输出均为 UTF-8 / LF，由本仓库脚本在本机（Windows 11 x64，Python 3.14.0，pytest 9.2.0，Playwright 1.62 / Chromium 1234 + Firefox 1538，Pillow 12，Node 24.14）实跑生成；重跑命令见每条。
> 参考解 = `solution/`；验收器 = `verifier/run_verifier.py`（独立 Python oracle + 30 项检查 + 7 闸门）。

## 0. 一眼结论

| 证据 | 文件 | 结果 |
| --- | --- | --- |
| 参考解自测 | `tests.txt` | **63 passed in 31.61s**（pytest + 无头 Chromium） |
| 独立验收 | `verifier-reference.json` / `.txt` | **100/100 · resolved**；30/30；7 闸门全过；分组 V 26/26、F 44/44、Q 20/20、S 10/10 |
| 变异测试 | `mutants.json` / `.txt` | 12/12 缺陷变体被指定检查捕获（`gate_failed`/`partial`）；空提交预检拒绝（rc=2）→ **13/13 caught** |
| 一键校验 | `verify-all-full.txt` | 环境版本（Python 3.14.0 / pytest 9.2.0 / Playwright 1.62 / Chromium 151.0.7922.34 / Firefox 153.0 / Pillow 12.1.1 / Node 24.14.0）+ 9 步全 PASS（pytest 63 passed → verifier 100/100 → 平衡 → 指纹 → 去重 0 → 跨浏览器 MATCH → 变异体 13/13） |
| 平衡自检 | `balance.txt` | 混合打法 victory（16 核心/64 击杀/3 漏怪/993 分/tick 876）；等待整备 933；只守礁道第 6 波失败（45 击杀/17 漏怪）；空守第 3 波失败（0 击杀/20 漏怪） |
| 跨浏览器冒烟 | `cross-browser.txt` + `screenshots/{chromium,firefox}-1280x720.png` | Chromium 与 Firefox 同场景 30 tick 状态 **MATCH**，0 报错 |
| 参考图重放 | `screenshots/ref-01..05.png`（= `materials/reference/`） | ref-02/ref-03 画布区域逐像素一致；HUD 抗锯齿抖动 0/10 像素（≤200，通道差 ≤4） |
| 指纹 | `identify.txt` | fingerprint `4bb93416c30655b6bfef91d40c4a46f09b6e0ad9ba257f2c2867efaf481c311d`；49 内容文件 |
| 去重 | `cross-check.txt` | 与 21 个既有交付（#10047/#12309/#10718/#11679/#8246–#8255 等）逐文件比对：**0 个相同内容文件** |
| 哈希 | `sha256sums.txt`、`../materials/SHA256SUMS` | 51 个交付文件哈希；数据/token/5 参考图哈希 |

## 1. 验收 1 — 四部分齐全、放一个目录/仓库

- 交付物：`task/TASK.md`、`task/feedback/round-1..3.md`；`materials/`（`data/game.json`、`design/tokens.json`、`design/VISUAL_SPEC.md`、5 张参考图、`render_reference.py`、`README.md`、`SHA256SUMS`）；`solution/`；`docs/RUBRIC.md` + `BLOCKING_CRITERIA.md` + `SOURCES_AND_LICENSES.md` + `DESIGN_NOTES.md`；`verifier/`；`identify.py`；`LICENSE`/`LICENSE-DOCS.md`。
- 检查项：`A1`（4 分，闸门）、`S1`（6 分）。
- 命令与输出：`python verifier/run_verifier.py --submission solution --out result.json` → `PASS A1 … 51 个四部分文件齐全`、`PASS S1 … 与既有交付内容文件 0 个相同`；`solution/tests/test_package.py::test_four_parts_present`（63 passed 中）。
- 复核：`git ls-files` 清单；`evidence/sha256sums.txt`。

## 2. 验收 2 — 干净环境启动运行、与需求逐条对应、达可交付水准

- 启动：`cd solution && python -m http.server 8000` → `http://127.0.0.1:8000/index.html`；零构建、零外网、零第三方运行时。
- 逐条对应：`task/TASK.md` §4 的 R1-01..R3-08 ↔ 63 条自测 ↔ 30 项 verifier（`docs/RUBRIC.md` 的「验收原文→判据」对照）。
- 实跑输出：
  - `evidence/tests.txt`：`63 passed in 31.61s`（引擎规则 28 + UI/交互 15 + 视觉 10 + 包/契约 10）。
  - `evidence/verify-all-full.txt`：一键校验 9 步全 PASS（环境版本 → pytest → verifier → 平衡 → 指纹 → 去重 → 跨浏览器 → 变异体 13/13）。
  - `evidence/verifier-reference.json`：`score 100/100 · status=resolved`，`A2` 零外网零报错 READY；`B2` 高低潮 22/30 格漏怪 tick 精确；`B10` 参考打法 victory/lives=16/kills=64/leaked=3/score=993/tick=876；`B11` 18 场景/602 tick + 参考打法终局与独立 oracle 全字段一致；`B1` 换数据（333 金/9 核心/2 波/弩炮 45/爬虫 30 血/清波 7）通关 score=233/gold=81/lives=9；`D1/D2` 1280×720 与 390×844 无溢出；`E1–E5` 画布取色与参考图重放。
  - `evidence/mutants.txt`：12 个定点缺陷（护甲、暴击、减速、目标策略、潮汐切换、淹没停火、潮汐台禁建、提前开波奖励、出售返还、清波金币、潮王漏怪、HUD 刷新）全部被指定检查捕获；空提交预检拒绝。
  - `evidence/cross-browser.txt`：Chromium/Firefox 状态一致。
  - `evidence/balance.txt`：混合打法/等待整备可赢；只守礁道与空守必败。
- 复核命令：`python -m pytest -q`（solution/）；`python verifier/run_verifier.py --submission solution --out result.json`；`python verifier/mutants/apply_mutants.py`；`node tools/balance_sim.mjs`；`python verifier/cross_browser_smoke.py`。

## 3. 验收 3 — rubric 对视觉/功能/定量有是/否判据

- 交付物：`docs/RUBRIC.md`（30 条：V 10 条 26 分 / F 13 条 44 分 / Q 5 条 20 分 / S 2 条 10 分；每条含判据、权重、判定方法、反例）、`docs/BLOCKING_CRITERIA.md`（7 闸门：A1/A2/A3/B2/B5/B11/E1）、`verifier/`（30 项自动检查，逐项 `pass/detail`）。
- 检查项：`B1`（换数据）、`B8`（确定性）、`B10`（可通关）、`B11`（oracle 对拍）、`B12`（必败）、`E1–E5`（视觉）、`D1–D4`（布局/token/对比度）。
- 实跑输出：`evidence/verifier-reference.json` 的 `checks[]`（30 项全部 `pass:true`）；`tests.txt` 中 `test_rubric_decidable_and_complete`、`test_tower_palette`、`test_enemy_palette`、`test_tide_plot_submerged_vs_socket`、`test_selection_ring_is_drawn`、`test_reference_render_is_reproducible`。
- 采样口径：`task/TASK.md` §7.3 与 `materials/design/VISUAL_SPEC.md` §6；实测值见 `verifier-reference.txt`（背景 V=0.14；低潮沙 hue 39.5/青 184.5；高潮青 175.1；潮汐台低 0.13→高 189.9；塔/敌 hue 命中；淹没轰炉 1.0→0.68、链雷 1.0→0.79；射程环 r=150 带 4273 像素；参考图 HUD 抖动 0/10 像素）。

## 4. 验收 4 — 素材来源与授权（覆盖训练并允许改写）

- 交付物：`docs/SOURCES_AND_LICENSES.md`（逐项来源表 + 合规声明 + 授权范围 + 可追溯核验 + 验证环境）、`LICENSE`（MIT）、`LICENSE-DOCS.md`（CC BY 4.0）、`materials/SHA256SUMS`、`identify.py`。
- 检查项：`S1`（6 分）、`A1`；自测 `test_sources_and_license_cover_training_eval_modify`、`test_identify_script`、`test_materials_match_solution_and_hashes`。
- 实跑输出：`evidence/identify.txt`（fingerprint 64 hex、49 内容文件、关键文件哈希）；`evidence/cross-check.txt`（21 个既有交付、0 个相同内容文件）；`materials/SHA256SUMS`（数据/token/5 参考图）。
- 结论：全部原创/合成；无第三方图片/字体/音频/模型/数据；无真实生产数据、隐私或凭证；授权明确覆盖 AI 训练、评测、改写与再分发。

## 5. 验收 5 — 属指定场景与题型、不与其他单重复

- 交付物：`task/TASK.md`（塔防 · Visual Coding 网页游戏 · 专家）、`materials/data/game.json`（16×9、双路径 30/22 格、20 塔位含 4 潮汐台、4 塔×3 级、6 敌、6 波、总敌 67）、`docs/DESIGN_NOTES.md`（难度来源/独立性/反作弊/边界）、`solution/tests/cross_check.py`。
- 检查项：`A1`、`S1`；自测 `test_game_data_integrity`、`test_cross_check_no_duplicate_content`、`test_feedback_rounds_are_client_voice`。
- 实跑输出：`evidence/cross-check.txt`：与 `clawhunt-10047`（贪吃蛇）、`clawhunt-12309`（产品短片）、`clawhunt-10718`（数据看板）、`clawhunt-11679`（日落数据动画）及 #8246–#8255 等共 21 个交付比对，**identical content files: 0**。
- 与既有交付的差异：题型（塔防 vs 贪吃蛇/视频/看板/全栈）、核心机制（双路径潮汐+潮汐台淹没+护甲/减速/溅射/连锁/策略+塔防经济+Boss 波）、数据、代码、素材、文案均为原创。

## 6. 复跑命令（全部）

```bash
cd clawhunt-10014/solution && python -m pytest -q                      # 63 passed
python verify_all.py --with-mutants --with-browser --out evidence/verify-all-full.txt  # 9 步全 PASS
python verifier/run_verifier.py --submission solution --out result.json # 100/100 · resolved
python verifier/mutants/apply_mutants.py                                # 12/12 + empty rejected
python verifier/cross_browser_smoke.py                                  # Chromium+Firefox MATCH
node solution/tools/balance_sim.mjs --verbose                           # 平衡三档
python materials/render_reference.py                                    # 参考图重放
python identify.py                                                      # 指纹
python solution/tests/cross_check.py --out evidence/cross-check.txt     # 0 相同内容文件
```

## 7. 环境与已知限制

- 验证环境：Windows 11 x64；Python 3.14.0；Node 24.14.0；pytest 9.2.0；Playwright 1.62（Chromium 1234、Firefox 1538）；Pillow 12。参考解运行时零依赖。
- 仅 Chromium 全量验收；Firefox 仅冒烟；WebKit 与真机不纳入；Linux/macOS 未实跑（纯静态前端 + 纯 Python verifier，按 README 可复跑）。
- 参考图 HUD 文本因 Chromium 抗锯齿允许 ≤200 像素 / 通道差 ≤4 的抖动；画布区域要求逐像素一致（实测 0 差异）。
- `evidence/` 为生成物：重跑上面的命令会重写本目录；`sha256sums.txt` 覆盖交付文件（不含 `evidence/` 自身）。
