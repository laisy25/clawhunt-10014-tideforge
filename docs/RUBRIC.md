# TIDEFORGE 验收 Rubric（30 条，全部「是/否」可判定）

> 适用对象：按 `task/TASK.md` 提交的解题作品（提交根）。
> 判定方式：`verifier/run_verifier.py --submission <提交根> --out result.json` 自动判定 30 条；每条给出**是/否**判据、权重、判定落点与反例。总分 100；`resolved` 要求 30/30 全过；核心闸门（见 `BLOCKING_CRITERIA.md`）任一失败 → `gate_failed`。
> 分组权重：**视觉 V 26**（10 条）/ **功能 F 44**（13 条）/ **定量 Q 20**（5 条）/ **交付合规 S 10**（2 条）。

## 0. 与平台 5 条验收标准的对应

| 平台验收原文 | 对应判据 | 交付物 | 复跑命令 | 证据落点 |
| --- | --- | --- | --- | --- |
| 1 四部分齐全，放一个目录/仓库 | A1、S1 | `task/TASK.md`、`task/feedback/round-1..3.md`、`materials/`、`solution/`、`docs/RUBRIC.md`、`docs/TRACEABILITY.md` | `python verifier/run_verifier.py --submission solution --out result.json`；`python solution/tests/cross_check.py` | `result.json` 的 `checks[A1]`/`checks[S1]`；`evidence/verifier-reference.txt`；`evidence/cross-check.txt` |
| 2 干净环境启动运行、与需求逐条对应、可交付水准 | A2、B2–B12、C1–C4、D1–D5、E1–E5 | `solution/`（零构建）；`docs/TRACEABILITY.md`（25 条需求全量矩阵） | `cd solution && python -m pytest -q`；`python verifier/run_verifier.py --submission solution --out result.json`；`python verify_all.py --with-mutants --with-browser` | `evidence/tests.txt`（63 passed）；`evidence/verifier-reference.json`（100/100 resolved）；`evidence/verify-all-full.txt`；`evidence/balance.txt`；`evidence/mutants.txt`；`evidence/cross-browser.txt` |
| 3 rubric 对视觉/功能/定量有是/否判据 | 本文件 30 条 + `BLOCKING_CRITERIA.md` + `verifier/` | `docs/RUBRIC.md`（V10/F13/Q5/S2）、`docs/BLOCKING_CRITERIA.md`（7 闸门）、`docs/TRACEABILITY.md` | `python verifier/run_verifier.py --submission solution --out result.json`；`python -m pytest tests/test_visual.py tests/test_package.py -q` | `result.json` 的 `checks[]`（30 项 `pass/detail`）；`evidence/verifier-reference.txt`；`evidence/INDEX.md` §3 |
| 4 素材来源与授权（训练/评测/改写） | S1、A1 | `docs/SOURCES_AND_LICENSES.md`（§1.1 逐素材授权清单）、`LICENSE`、`LICENSE-DOCS.md`、`materials/SHA256SUMS`、`identify.py` | `python identify.py --list`；`python solution/tests/cross_check.py`；`sha256sum -c materials/SHA256SUMS` | `evidence/identify.txt`（指纹 + 49 文件哈希）；`evidence/cross-check.txt`（21 个交付、0 相同）；`materials/SHA256SUMS`；`evidence/sha256sums.txt`（52 文件） |
| 5 指定场景题型、不与其他单重复 | A1、S1 | `task/TASK.md`、`materials/data/game.json`、`docs/DESIGN_NOTES.md`、`docs/TRACEABILITY.md`、`solution/tests/cross_check.py` | `python solution/tests/cross_check.py --out evidence/cross-check.txt`；`python identify.py --compare <另一题包>` | `evidence/cross-check.txt`（21 个既有交付 0 相同内容文件）；`evidence/identify.txt`；`docs/DESIGN_NOTES.md` §2 |

## 1. 视觉 V（26 分，10 条）

| ID | 判据（是/否） | 权重 | 判定方法与落点 | 反例（判否） |
| --- | --- | --- | --- | --- |
| V1 | 画布底色为深墨蓝、低潮礁道为暖沙、低潮海道为青绿 | 4 | `E1`：低潮采样场景截图，背景 `(11,0)` V≤0.22；礁道 `(1,1)` hue 30–56/S≥0.30/V≥0.45；海道 `(4,7)` hue 170–200/S≥0.30/V≥0.35 | 背景发白/发灰；礁道与海道同色；路径没画出来 |
| V2 | 高潮时海道变亮、礁道压暗、潮汐台变青绿水面 | 3 | `E1`+`E3`：高潮场景海道 V≥0.60、礁道 V≤0.48；潮汐台 `(9,6)` 偏移 `(-11,+11)` hue 170–205/S≥0.45/V≥0.35；低潮同点 V≤0.25 | 潮汐切换无视觉变化；潮汐台低潮也发青；高潮海道不亮 |
| V3 | 四类塔中心色可区分且与 token 一致 | 3 | `E2`：塔位 0/1/5/7 分别建弩炮/霜塔/轰炉/链雷，塔心取色：弩炮 hue 28–48、霜塔 178–200、轰炉 10–28、链雷 245–272，S/V 达阈值 | 塔用 emoji/文字代替；中心色被动画洗掉；塔色互换 |
| V4 | 五类普通敌人中心色可区分 | 3 | `E2`：低潮场景放爬虫/游鱼/甲壳兽/铁壳蟹/水母，按快照 `x,y` 取色，hue 与 S/V 达阈值 | 敌人只有一种颜色；中心被血条/特效覆盖 |
| V5 | 淹没塔明显变暗 | 2 | `E3`：高潮时塔位 15/16（潮汐台）塔心 V 比同类型正常塔（19/13）低 ≥0.10 | 淹没塔照常高亮；看不出被淹 |
| V6 | 选中塔显示射程环 | 2 | `E4`：选塔前后截图差分，半径 `range` 附近 ≥40 个变化像素、塔心 26px 内 ≥20 个 | 选塔无任何视觉反馈；射程圈半径与数值不符 |
| V7 | 桌面 1280×720 布局完整、无横/纵向溢出 | 2 | `D1`：全部必需 testid 可见；`scrollWidth ≤ 1281`、`scrollHeight ≤ 722`；棋盘与侧栏都在视口内 | 侧栏被挤出屏幕；出现横向滚动条；棋盘被裁切 |
| V8 | 移动端 390×844 单列、无横向溢出、画布宽 ≥330、可点塔建造 | 3 | `D2`：`scrollWidth ≤ 391`；`board.width ≥ 330`；塔键/侧栏/图鉴/按钮可见；点塔键 + 点塔位后 `towers` 增加 | 横向溢出；画布过窄；点塔位不建造 |
| V9 | `design/tokens.json` 的 token 生效 | 2 | `D3`：`:root` 的 `--c-ink/ink2/sea/foam/amber/ember/ice/violet/coral/text/muted` 计算值等于 token；`--board-width=880px`、`--sidebar-width=300px` | token 只写在 CSS 里没读 JSON；颜色与 token 不一致 |
| V10 | 文本对比度达 WCAG AA，且参考图可复现 | 4 | `D4`：正文/ink ≥7、muted/ink2 ≥4.5、amber/coral/foam/sand ≥4.5；`E5`：按参考场景重渲染，ref-02/ref-03 画布区域逐像素一致、HUD 抖动 ≤200 像素且通道差 ≤4 | 正文对比度不足；参考图与实现无关（手绘/贴图） |

> 说明：V10 合并「对比度」与「参考图可复现」两条独立断言，二者都满足才判是。

## 2. 功能 F（44 分，13 条）

| ID | 判据（是/否） | 权重 | 判定方法与落点 | 反例（判否） |
| --- | --- | --- | --- | --- |
| F1 | 干净环境启动：零外网、零报错、`READY`、HUD 初值正确 | 4 | `A2`：仅同源请求；无 `pageerror`/`console.error`；`status=idle`、`gold=260`、`lives=20`、`wave=1/6`、`READY` 可见 | 引 CDN/字体/图片；启动报错；初值不对 |
| F2 | `data-testid` 契约完整 | 3 | `A3`：36 个必需 testid 各存在 1 个；`board` 为 `<canvas>` 960×540；`overlay`/`toast` 行为正确 | 缺 testid；board 不是 canvas；多个重复 |
| F3 | 潮汐双路径与潮汐台淹没规则 | 5 | `B2`：低潮 30 格（1800px）/高潮 22 格（1320px）漏怪时刻；高潮潮汐台不可建、其上塔停火且冷却冻结；低潮恢复；清波后 `tide` 切到下一波 | 高低潮同一条路；高潮还能在潮汐台造塔；淹没塔照常开火 |
| F4 | 建造/升级/出售/策略经济 | 4 | `B3`：四塔造价与 `game.json` 一致；升级扣下一级造价、累加 `invested`、满级拒绝；出售返还 `floor(invested×70%)`；非法/缺钱/占用/非运行态拒绝 | 造价写死；出售返还比例错；暂停还能造塔 |
| F5 | 目标策略四态选择正确 | 3 | `B4`：近脆/远坦两敌，`first`/`strongest` 打远坦，`last`/`weakest` 打近脆（按被击掉血判定）；并列取小 id | 策略按钮只是装饰；四种策略结果相同 |
| F6 | 伤害/护甲/暴击/减速/免疫规则 | 5 | `B5`：`max(1, raw-armor)`（霜塔 6 vs 甲 10 → 1；链雷 30 vs 甲 10 → 20）；暴击 22/44（对甲 6 → 16/38），100 seed 暴击数 10–32 且同 seed 可复现；减速 40%/24 tick 首拍 18×0.6 且逐拍衰减；水母/潮王免疫减速 | 护甲没生效；暴击每次不同；减速永久/不减速 |
| F7 | 溅射与连锁规则 | 3 | `B6`：轰炉以目标为圆心 70px 溅射（目标 170→136、近邻 60→20、70px 外 110 不变）；链雷 3 跳 30/18/11（对甲 2 的 wisp 28），按最近未命中敌人跳、距离同取小 id | 溅射打全场；链雷不衰减；连锁跳错目标 |
| F8 | 波次生成、整备倒计时、提前开波、清波与胜负 | 4 | `B7`：计划 tick 精确；整备 3→0 后下一 tick 开波；提前开波 +10 分不加金币、`prepTicks=0`、下一 tick 生成；清波 +30 金币/+30 分并切潮汐；末波 +`lives×10` 且 `victory`；核心 ≤0 → `gameover`（先于清波） | 波次时间错位；提前开波加金币；漏光最后一怪被判胜利 |
| F9 | `best` 持久化 | 2 | `B9`：击杀后 `best=max(best,score)` 写 `localStorage["tideforge.best"]`；`loadScenario` 不降 best；刷新后恢复；`restart` 保留 best | best 不更新；刷新丢失；重开清零 |
| F10 | HUD 文本格式与遮罩四态 | 3 | `C1`：`hud-wave/tide/prep/gold/lives/score/best/kills/seed` 格式；`READY/PAUSED/DEFEAT/VICTORY` 标题与详情；运行中遮罩隐藏 | 分数不补零；DEFEAT 不显示分数；运行中遮罩还在 |
| F11 | 按钮、键盘、点击交互 | 3 | `C2`：开始/暂停/提前开波/重开/音效按钮文案与禁用态；`1–4/U/X/T/Space/P/R/Esc`；点塔位建造/选塔、点空地取消；键盘 `repeat` 忽略 | 按钮点了没反应；键盘无效；空格触发页面滚动 |
| F12 | 塔栏、信息面板与禁用态 | 3 | `C3`：未选择/建造预览/选中塔三态文案与数值；霜塔策略按钮禁用；满级显示「已满级」并禁用；升级/出售按钮状态 | 信息面板永远空白；霜塔也能切策略；满级还能升 |
| F13 | toast 与音效开关 | 2 | `C4`：提前开波/清波/自动开波 toast 文案与显隐；`btn-sound` 切换 `aria-pressed`、文案与 `localStorage["tideforge.sound"]`，刷新恢复 | 无 toast；音效开关不持久化 |

## 3. 定量 Q（20 分，5 条）

| ID | 判据（是/否） | 权重 | 判定方法与落点 | 反例（判否） |
| --- | --- | --- | --- | --- |
| Q1 | 换 `data/game.json` 后整体跟随数据 | 4 | `B1`：复制提交到临时目录，替换为 `verifier/custom_data/game.json`（起始金币 333/核心 9/2 波/弩炮 45/爬虫 30 血/清波 7）后重跑：HUD 初值、塔价、波数、清波奖励、敌人血量、胜利判定全部跟随 | 数值写死；换数据后仍 6 波/260 金币 |
| Q2 | 同 seed 同操作 → 同状态 | 3 | `B8`：两页面同 seed 同操作 200 tick 后快照（除 best）逐字段相等；重开后重放仍相等 | 结果依赖真实时间/随机；重开不可复现 |
| Q3 | 参考打法可通关（平衡可赢） | 4 | `B10`：用 `verifier/scenarios.py` 的参考打法（等价 `solution/tools/balance_sim.mjs`）通关：`victory`、`lives=16`、`kills+leaked=67`、`score=993`（等待开波 933） | 任何打法都赢不了；空守也能赢 |
| Q4 | 独立 oracle 18 场景逐 tick 全字段对拍 | 7 | `B11`：`verifier/oracle.py` 独立重写规则，18 个随机场景（含暴击、减速、溅射、连锁、潮汐、漏怪、清波、提前开波）逐 tick 对比 `tick/status/phase/wave/tide/prepTicks/gold/lives/score/kills/leaked/towers/enemies/plots/lastEvent`；位置容差 1e-6 | 任一场景任一 tick 任一字段不一致；状态机与规则不符 |
| Q5 | 空守必败、只守低潮必败 | 2 | `B12`：不建塔 → 第 3 波 `gameover`（20 漏怪、0 击杀）；只建低潮塔位 → 第 6 波失败（17 漏怪、45 击杀） | 空守也能通关；只守一条路也能赢 |

## 4. 交付合规 S（10 分，2 条）

| ID | 判据（是/否） | 权重 | 判定方法与落点 | 反例（判否） |
| --- | --- | --- | --- | --- |
| S1 | 四部分齐全且可独立使用 | 4 | `A1`：`task/TASK.md` + `task/feedback/round-1..3.md`；`materials/`（数据/token/规格/5 参考图）；`solution/`（入口/源码/数据/设计/README/测试）；`docs/RUBRIC.md` + `BLOCKING_CRITERIA.md`；`verifier/`；`SOURCES_AND_LICENSES.md`；`LICENSE` | 缺反馈轮次；参考图缺失；rubric 不成体系 |
| S2 | 来源与授权覆盖训练/评测/改写；场景与题型唯一、不与其他单重复 | 6 | `S1`：`SOURCES_AND_LICENSES.md` 明确原创、无真实数据/隐私/凭证、授权覆盖 AI 训练/评测/改写；`LICENSE`(MIT)+`LICENSE-DOCS.md`(CC BY 4.0)；`identify.py` 指纹；`tests/cross_check.py` 与既有交付逐文件比对 0 个相同内容文件；`TASK.md` 场景为塔防 Visual Coding 网页游戏 | 含第三方未授权素材；含真实生产数据；与既有题包内容重复；授权未覆盖训练 |

## 5. 判定与通过线

- **resolved**：30/30 全过（100/100）。
- **gate_failed**：7 条核心闸门（A1、A2、A3、B2、B5、B11、E1）任一失败，即使部分分高也不予验收。
- **partial**：闸门通过但有一般项失败；按 `failed_checks` 与分数决定收/返工。
- 参考解实测 **100/100 · resolved**；空提交 0 分；变异体逐个被指定检查捕获（见 `evidence/mutants.txt`）。

## 6. 每条判据的机器落点（可执行）

统一入口：`python verifier/run_verifier.py --submission solution --out result.json`；结果在 `result.json` 的 `checks[]`（按 `id` 查 `pass/detail`）与 `failed_checks`/`gate_failed`。下表给出每条 rubric 的 verifier 检查项、机器落点与对应 pytest 用例（`cd solution && python -m pytest -q`）。`--only <id>` 未提供；需要单查某项时直接读 `result.json` 中对应 `checks[id]`，或跑对应 pytest 用例（`python -m pytest tests/test_engine.py::test_xxx -q`）。

| Rubric | verifier | result.json 落点 | pytest 用例 / 落点 |
| --- | --- | --- | --- |
| V1 | E1 | `checks[E1].detail`（背景/低潮礁道/低潮海道 RGB） | `test_visual.py::test_low_tide_path_palette`、`test_canvas_background_is_dark` |
| V2 | E1+E3 | `checks[E1].detail`、`checks[E3].detail` | `test_visual.py::test_high_tide_path_palette`、`test_tide_plot_submerged_vs_socket` |
| V3 | E2 | `checks[E2].detail`（四塔 hue/S/V） | `test_visual.py::test_tower_palette` |
| V4 | E2 | `checks[E2].detail`（五敌 hue/S/V） | `test_visual.py::test_enemy_palette` |
| V5 | E3 | `checks[E3].detail`（淹没/正常 V 对比） | `test_visual.py::test_submerged_tower_is_faded` |
| V6 | E4 | `checks[E4].detail`（差分像素/环带计数） | `test_visual.py::test_selection_ring_is_drawn` |
| V7 | D1 | `checks[D1].detail`（29 项可见/无溢出/几何） | `test_ui.py::test_desktop_layout_1280x720` |
| V8 | D2 | `checks[D2].detail`（390×844/棋盘宽/点按建造） | `test_ui.py::test_mobile_layout_and_tap` |
| V9 | D3 | `checks[D3].detail`（11 色 + 字体 + 布局变量） | `test_ui.py::test_tokens_applied` |
| V10 | D4+E5 | `checks[D4].detail`、`checks[E5].detail` | `test_ui.py::test_text_contrast_wcag_aa`、`test_visual.py::test_reference_render_is_reproducible` |
| F1 | A2 | `checks[A2].detail`（零外网/零报错/READY/初值） | `test_engine.py::test_boot_clean_idle` |
| F2 | A3 | `checks[A3].detail`（36 testid/canvas/overlay） | `test_ui.py::test_required_testids_and_canvas` |
| F3 | B2 | `checks[B2].detail`（22/30 格、淹没、清波切潮汐） | `test_engine.py::test_path_lengths_and_leak_timing`、`test_high_tide_submerges_tide_plots`、`test_wave_clear_bonus_and_tide_switch` |
| F4 | B3 | `checks[B3].detail`（造价/升级/出售/拒绝） | `test_engine.py::test_build_costs_follow_data`、`test_upgrade_sell_and_refund`、`test_build_rejections` |
| F5 | B4 | `checks[B4].detail`（四策略命中） | `test_engine.py::test_targeting_policies` |
| F6 | B5 | `checks[B5].detail`（护甲/暴击/减速/免疫） | `test_engine.py::test_armor_floor_and_slow_application`、`test_bolt_crit_is_seeded`、`test_slow_movement_and_decay`、`test_slow_immune_enemies` |
| F7 | B6 | `checks[B6].detail`（溅射/连锁数值） | `test_engine.py::test_mortar_splash_and_armor`、`test_arc_chain_falloff` |
| F8 | B7 | `checks[B7].detail`（整备/提前开波/漏怪判负） | `test_engine.py::test_prep_countdown_starts_wave`、`test_early_call_scores_no_gold`、`test_boss_leak_ends_run` |
| F9 | B9 | `checks[B9].detail`（best 写入/恢复） | `test_engine.py::test_best_score_persists`、`test_ui.py::test_best_score_shown_in_hud` |
| F10 | C1 | `checks[C1].detail`（HUD 格式/遮罩四态） | `test_ui.py::test_hud_text_formats`、`test_overlay_states` |
| F11 | C2 | `checks[C2].detail`（按钮/键盘/点击） | `test_ui.py::test_buttons_state_and_click`、`test_keyboard_shortcuts`、`test_canvas_click_build_select_upgrade_sell` |
| F12 | C3 | `checks[C3].detail`（信息面板/策略禁用/满级） | `test_ui.py::test_tower_info_panel_states` |
| F13 | C4 | `checks[C4].detail`（toast/音效持久化） | `test_ui.py::test_toast_events`、`test_sound_toggle_persists` |
| Q1 | B1 | `checks[B1].detail`（换数据 333/9/2 波通关） | `test_engine.py::test_data_driven_with_overridden_game_json` |
| Q2 | B8 | `checks[B8].detail`（200 tick 快照相等） | `test_engine.py::test_same_seed_same_actions_same_state` |
| Q3 | B10 | `checks[B10].detail`（993/933 分通关） | `test_engine.py::test_full_playthrough_victory`、`test_waiting_for_prep_wins_without_early_bonus` |
| Q4 | B11 | `checks[B11].detail`（18 场景/602 tick + 终局） | `verifier/oracle.py` + `verifier/scenarios.py`（独立实现，无 pytest 等价） |
| Q5 | B12 | `checks[B12].detail`（空守/只守低潮） | `test_engine.py::test_idle_defence_loses` |
| S1 | A1 | `checks[A1].detail`（51 项文件） | `test_package.py::test_four_parts_present`、`test_task_contract_sections` |
| S2 | S1 | `checks[S1].detail`（授权/指纹/去重 0） | `test_package.py::test_sources_and_license_cover_training_eval_modify`、`test_identify_script`、`test_cross_check_no_duplicate_content` |

> 一键复跑：`python verify_all.py --with-mutants --with-browser --out evidence/verify-all.txt`（环境版本 → pytest → verifier → 平衡 → 指纹 → 去重 → 跨浏览器 → 变异体）。
