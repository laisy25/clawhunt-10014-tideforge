# 需求 → rubric → verifier → 测试 全量追踪矩阵

> 覆盖 `task/TASK.md` §4 的全部 25 条需求编号（R1-01..R1-09、R2-01..R2-08、R3-01..R3-08），不是示例映射。
> 列含义：**需求** = `TASK.md` 编号与摘要；**rubric** = `docs/RUBRIC.md` 判据号；**verifier** = `verifier/run_verifier.py` 的 `checks[id]`；**pytest** = `solution/tests/` 用例（`cd solution && python -m pytest -q`，63 passed）；**证据** = `evidence/` 落点。
> 统一复跑：`python verify_all.py --with-mutants --with-browser --out evidence/verify-all-full.txt`（9 步全 PASS）。

| 需求 | 摘要 | rubric | verifier | pytest 用例 | 证据 |
| --- | --- | --- | --- | --- | --- |
| R1-01 | 16×9 / 画布 960×540 / READY / 初值 260 金 20 核心 | F1、F2、F10、V7 | A2、A3、C1、D1 | `test_boot_clean_idle`、`test_required_testids_and_canvas`、`test_hud_text_formats`、`test_desktop_layout_1280x720` | `verifier-reference.txt`（A2/A3/C1/D1）；`screenshots/ref-01-idle.png` |
| R1-02 | 低潮礁道 30 格 / 1800px，连续移动 | F3 | B2 | `test_path_lengths_and_leak_timing` | `verifier-reference.txt`（B2）；`balance.txt` |
| R1-03 | 四塔、建造与拒绝（占用/缺钱/非法/非运行态） | F4、V3 | B3、E2 | `test_build_costs_follow_data`、`test_build_rejections`、`test_tower_palette` | `verifier-reference.txt`（B3/E2） |
| R1-04 | 升级 3 级、满级拒绝、出售 70% 返还 | F4 | B3 | `test_upgrade_sell_and_refund` | `verifier-reference.txt`（B3） |
| R1-05 | 六类敌人：护甲 6/10、水母/潮王免疫减速、潮王 Boss | F6、V4 | B5、E2 | `test_enemy_palette`、`test_armor_floor_and_slow_application`、`test_slow_immune_enemies`、`test_boss_leak_ends_run` | `verifier-reference.txt`（B5/E2） |
| R1-06 | 漏怪扣核心、核心 ≤0 判负、清空 6 波判胜 | F3、F8 | B2、B7、B10、B12 | `test_boss_leak_ends_run`、`test_full_playthrough_victory`、`test_idle_defence_loses` | `verifier-reference.txt`（B7/B10/B12）；`balance.txt` |
| R1-07 | 暂停/继续/重开/开始；遮罩 READY/PAUSED/DEFEAT/VICTORY | F10、F11 | C1、C2 | `test_overlay_states`、`test_buttons_state_and_click`、`test_start_pause_resume_restart` | `verifier-reference.txt`（C1/C2） |
| R1-08 | best 写入 `localStorage["tideforge.best"]`，刷新恢复 | F9 | B9 | `test_best_score_persists`、`test_best_score_shown_in_hud` | `verifier-reference.txt`（B9） |
| R1-09 | 固定 tick、`?seed`、暴击 RNG、同 seed 可复现 | Q2、F6 | B8、B5、B11 | `test_same_seed_same_actions_same_state`、`test_bolt_crit_is_seeded`、`test_seed_from_url` | `verifier-reference.txt`（B8/B5/B11）；`verifier/oracle.py` |
| R2-01 | 潮汐双路径 30/22 格、1/3/5 低潮 2/4/6 高潮、清波切潮汐 | F3 | B2、B11 | `test_path_lengths_and_leak_timing`、`test_wave_clear_bonus_and_tide_switch` | `verifier-reference.txt`（B2/B11） |
| R2-02 | 潮汐台 14–17 高潮禁建、停火、冷却冻结；低潮恢复 | F3、V2、V5 | B2、E1、E3 | `test_high_tide_submerges_tide_plots`、`test_tide_plot_submerged_vs_socket`、`test_submerged_tower_is_faded` | `verifier-reference.txt`（B2/E1/E3）；`screenshots/ref-03-hightide.png` |
| R2-03 | 目标策略四态、并列取小 id、霜塔拒绝策略 | F5 | B4 | `test_targeting_policies`、`test_select_policy_and_frost_exception` | `verifier-reference.txt`（B4） |
| R2-04 | 提前开波 +10 分、不加金币、`prepTicks=0`、下一 tick 开波 | F8 | B7 | `test_early_call_scores_no_gold` | `verifier-reference.txt`（B7） |
| R2-05 | 整备倒计时开波、清波 +30 金/分、末波 +`lives×10`、胜利 | F8、Q3 | B7、B10 | `test_prep_countdown_starts_wave`、`test_wave_clear_bonus_and_tide_switch`、`test_full_playthrough_victory`、`test_waiting_for_prep_wins_without_early_bonus` | `verifier-reference.txt`（B7/B10）；`balance.txt` |
| R2-06 | 全部数值来自 `data/game.json`，换数据整体跟随 | Q1 | B1 | `test_data_driven_with_overridden_game_json`、`test_game_data_integrity`、`test_materials_match_solution_and_hashes` | `verifier-reference.txt`（B1）；`verifier/custom_data/game.json` |
| R2-07 | `max(1, raw-armor)`、暴击先倍率后护甲、减速刷新/衰减、免疫 | F6 | B5 | `test_armor_floor_and_slow_application`、`test_slow_movement_and_decay`、`test_bolt_crit_is_seeded`、`test_slow_immune_enemies` | `verifier-reference.txt`（B5） |
| R2-08 | 轰炉溅射半径、链雷最近跳/衰减 60%/上限/护甲 | F7 | B6 | `test_mortar_splash_and_armor`、`test_arc_chain_falloff` | `verifier-reference.txt`（B6） |
| R3-01 | 视觉按参考图；token 生效；画布取色 | V1–V10 | E1–E5、D3 | `test_low_tide_path_palette`、`test_high_tide_path_palette`、`test_tower_palette`、`test_enemy_palette`、`test_tokens_applied`、`test_reference_render_is_reproducible` | `verifier-reference.txt`（E1–E5/D3）；`screenshots/ref-01..05.png` |
| R3-02 | 桌面 1280×720 布局完整、无溢出 | V7 | D1 | `test_desktop_layout_1280x720` | `verifier-reference.txt`（D1）；`screenshots/ref-02-lowtide.png` |
| R3-03 | 移动 390×844 单列、无横向溢出、画布 ≥330、可点按建造 | V8 | D2 | `test_mobile_layout_and_tap` | `verifier-reference.txt`（D2）；`screenshots/ref-05-mobile.png` |
| R3-04 | 遮罩四态与文案、运行中隐藏、DEFEAT/VICTORY 详情 | F10 | C1 | `test_overlay_states` | `verifier-reference.txt`（C1）；`screenshots/ref-04-victory.png` |
| R3-05 | 正文/关键数字 WCAG AA 对比度 | V10 | D4 | `test_text_contrast_wcag_aa` | `verifier-reference.txt`（D4：17.2/7.8/10.8/6.3/14.9/8.8） |
| R3-06 | 调试钩子、`?test=1`、36 个 `data-testid`、快照契约 | F2、Q2 | A3、B8、B11 | `test_required_testids_and_canvas`、`test_snapshot_schema`、`test_same_seed_same_actions_same_state` | `verifier-reference.txt`（A3/B8/B11）；`task/TASK.md` §5.7–5.8 |
| R3-07 | 选中射程环、开火/命中/击杀/漏怪/清波反馈、toast、reduced-motion | V6、F13 | E4、C4 | `test_selection_ring_is_drawn`、`test_toast_events` | `verifier-reference.txt`（E4/C4） |
| R3-08 | WebAudio 合成音效、`btn-sound` 开关与持久化 | F13 | C4 | `test_sound_toggle_persists` | `verifier-reference.txt`（C4） |

## 说明

- 25 条需求全部有：rubric 判据、verifier 检查项、至少一个 pytest 用例、evidence 落点；无「只给编号区间」的条目。
- 验收原文 5 条 → 交付物/用例/证据的对照见 `docs/RUBRIC.md` §0 与 §6；逐条命令见 `evidence/INDEX.md` §1–§5。
- 机器判定：`verifier/run_verifier.py` 的 `checks[]` 逐项 `pass/detail`；`docs/RUBRIC.md` §6 给出 30 条 rubric 的 `result.json` 落点与 pytest 用例。
