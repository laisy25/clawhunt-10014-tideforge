# TIDEFORGE 核心闸门与验收流程

> 配套 `docs/RUBRIC.md` 与 `verifier/run_verifier.py`。闸门是「一票否决」项：即使部分分很高，闸门失败也判 `gate_failed`，需按 `checks[].detail` 指出的反例退回。

## 1. 七条核心闸门

| 闸门 | 检查项 | 为什么是闸门 | 失败时的典型反例 |
| --- | --- | --- | --- |
| G1 | `A1` 交付文件与四部分齐全 | 缺件就不是一道完整题 | 没有反馈轮次、参考图、rubric 或数据文件 |
| G2 | `A2` 干净启动 / 零外网 / 零报错 | 打不开或依赖外网即不可交付 | 引 CDN/字体/图片；`pageerror`；`READY` 不出现 |
| G3 | `A3` testid 与 DOM 契约 | 机器判定的入口；缺了无法验收 | 缺 `hud-gold`、`board` 不是 canvas、`overlay` 不隐藏 |
| G4 | `B2` 潮汐双路径与淹没规则 | 本题的「专家复杂度」核心 | 高低潮同路；高潮还能在潮汐台造塔；淹没塔照常开火 |
| G5 | `B5` 伤害/护甲/暴击/减速/免疫 | 战斗规则错则整局不可信 | 护甲没扣；暴击不可复现；水母被减速；霜塔 6 打甲 10 变成 0 |
| G6 | `B11` 独立 oracle 对拍 | 防「只为断言写死」；状态机必须真按规则跑 | 任一场景任一 tick 任一字段不一致 |
| G7 | `E1` 画布配色（背景/路径/潮汐台） | 这是 Visual Coding 题，画面必须真的渲染出来 | 画布空白/纯色；路径与背景同色；潮汐台不随潮汐变化 |

## 2. 验收流程（买家 3 步）

1. `python verifier/run_verifier.py --submission <提交根> --out result.json`（约 40–70 秒；需 Chromium + Pillow）。
2. 看 `result.json`：
   - `status="resolved"`（30/30，100/100）→ 通过；
   - `status="gate_failed"` → 按 `gate_failed` 与 `checks[].detail` 指出反例、退回；
   - `status="partial"` → 按 `failed_checks` 与分数决定收/返工。
3. 可选：人工对照 `materials/reference/ref-02-lowtide.png`、`ref-03-hightide.png` 复核观感；`docs/RUBRIC.md` §1 给出每条视觉判据的采样口径。

## 3. 判定口径

- 每条检查输出 `pass: true/false` 与 `detail`；`detail` 必须给出可复核的事实（快照字段/像素 RGB/几何数值），而不是「看起来不对」。
- 参考解：`100/100 · resolved`；空提交：`0 分 · gate_failed`；变异体：每个缺陷至少被 1 条指定检查捕获（见 `evidence/mutants.txt`）。
- `oracle.py` 与参考解**零共享代码**：Python 独立实现 tick 顺序、目标选择、伤害/护甲/暴击/减速/溅射/连锁、潮汐路径、整备/开波/清波/胜负；`B11` 的 18 个场景覆盖暴击触发/不触发、减速衰减、免疫、护甲下限、溅射边界、连锁 3 跳、潮汐淹没、漏怪、清波切潮汐、提前开波、空守失败、参考打法通关等分支。

## 4. 返工与修改边界

- 闸门失败：按反例修复后重跑；同一提交可多次运行 verifier（无副作用）。
- 一般项失败：按 `RUBRIC.md` 权重扣分；`partial` 是否收由买家决定。
- 只改文案/样式/文档不触发换题；改 `data/game.json` 语义、`TASK.md` §5 规则或闸门本身视为换题，需重新评估。
