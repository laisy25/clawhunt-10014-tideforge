# TIDEFORGE · 潮铸防线 — Visual Coding 题目任务书（解题者版）

> **题号** #10014（客户侧子项编号 #01087）｜ **场景** 塔防 · Visual Coding 网页游戏 ｜ **难度** 专家
> **交付形态** 零构建、零外网的静态网页游戏（`index.html` + 原生 CSS/JS + 两份 JSON 数据）
> **配套材料** `materials/`（参考图 / 数据 / token / 视觉规格）、`task/feedback/`（三轮原始委托与反馈）
> **验收** `docs/RUBRIC.md` + `docs/BLOCKING_CRITERIA.md`；出题方验收器在 `verifier/`（正式发题时**不**随题面发放，仅 `task/` 与 `materials/` 给解题者）

---

## 0. 一句话任务

用原生 Web 技术实现一个可运行、可交互、可渲染的潮汐主题塔防游戏 **TIDEFORGE（潮铸防线）**：16×9 棋盘、低潮/高潮双路径、4 种可升级塔、6 类敌人（含护甲/免疫减速/Boss）、6 波数据驱动波次、严格的确定性 tick 引擎、可自动验收的调试钩子，以及与参考图一致的桌面/移动端视觉；在干净环境用 `python -m http.server` 打开即可玩。

## 1. 背景与委托

「潮铸工坊」是一间做海港文旅互动装置的小工作室，想为海边「潮汐节」做一款**打开浏览器就能玩**的塔防小游戏，同时把它作为内部 AI 编程评测的 Visual Coding 样题：既要看起来像认真做过美术的成品，也要**每个行为都能被机器判定**。

他们陆续给了三轮反馈（见 `task/feedback/`）：
- **R1**：先做一条能跑、能玩、有海港质感的塔防：16×9 棋盘、一条礁道、弩炮/霜塔/轰炉三种塔、三种敌人、6 波、金币/核心/波次/暂停/重开/最高分；固定 tick 可复现；留自动化验收钩子。
- **R2**：试玩后觉得太单调——加入**潮汐**：低潮走礁道（长）、高潮走海道（短），四块潮汐台在高潮被淹没；加入链雷塔、重甲/免疫减速敌人、潮王 Boss、目标策略切换、提前开波奖励、塔升级/出售；所有关卡、塔、敌人、波次与规则数据外置到 `data/game.json`，不要写死在代码里。
- **R3**：设计定稿（参考图 + `design/tokens.json` + `design/VISUAL_SPEC.md`），补移动端、键盘操作、遮罩文案、对比度与无障碍；并给出可被独立 verifier 逐条判定的 DOM / 快照 / 调试钩子契约。

最终验收口径以本任务书 §5–§7 为准；三轮反馈保留作为需求演进证据。

## 2. 交付物与运行契约

提交一个目录（下称**提交根**），至少包含：

| 路径 | 要求 |
| --- | --- |
| `index.html` | 唯一入口；由静态 HTTP 服务访问 `/<path>/index.html` 即可运行 |
| `data/game.json` | **原样复制** `materials/data/game.json`（JSON 语义必须完全一致；不得改动任何字段） |
| `design/tokens.json` | 复制 `materials/design/tokens.json`；页面必须让它生效（见 §6.4） |
| 其余源码/样式 | 自定；建议 `src/`、`styles.css`。不得使用打包器/转译器/框架运行时 |

- **零构建**：没有 npm install / build 步骤；`python -m http.server 8000` 后访问 `http://127.0.0.1:8000/index.html` 即可。
- **零外网**：不得请求任何外部 URL（CDN、字体、图片、统计、API）；所有资源同源或内联。字体只用系统字体栈（参考 `design/tokens.json` 的 `font`）。
- **无第三方素材**：图标/图形用 CSS/SVG/Canvas 自绘；不得引入未授权图片、字体或音效文件（参考解用 WebAudio 合成音效）。
- **浏览器**：以 Chromium（桌面 1280×720、移动 390×844）为准；`localStorage` 可写。
- **数据文件是唯一事实源**：网格、路径、塔位、潮汐台、塔/敌人数值、波次、规则常量全部来自 `data/game.json`；验收会把 `data/game.json` 换成另一份（改起始金币/核心/波数/塔价/敌人血量）再跑，必须整体跟着变（见 §7）。
- **禁止作弊**：`window.__TIDEFORGE__` 返回的状态必须与画布实际渲染、DOM 实际文本一致；不得为通过断言写死结果或跳帧伪造。

## 3. 视觉规格

参考图在 `materials/reference/`：
- `ref-01-idle.png`：1280×720 初始 READY 态（遮罩覆盖棋盘）。
- `ref-02-lowtide.png`：1280×720 低潮第 3 波中局（选中轰炉，显示射程环）。
- `ref-03-hightide.png`：1280×720 高潮第 4 波中局（潮汐台被淹没、潮汐台上的塔停火变暗）。
- `ref-04-victory.png`：1280×720 结算 VICTORY 态。
- `ref-05-mobile.png`：390×844 移动端（@2x，整页）。

参考图是「终稿视觉目标」：实现不必逐像素复刻，但**布局同构、语义元素与配色、层级与质感**要一眼对得上。视觉 token 在 `materials/design/tokens.json`；文字规格 `materials/design/VISUAL_SPEC.md`。

关键视觉约定（验收会按坐标取色，见 §7.3）：
- 页面底色深墨蓝（`ink #07111A` 系），棋盘「深墨底 + 细网格 + 四角青色括号 + 水印」；
- 低潮礁道：暖沙色（`sand #D9B36C` / `sandHi #F2D79B`）带虚线中线；高潮时变暗；
- 高潮海道：青绿（`seaHi #1C6E7E` / `foam #9FF3E4`）带虚线水纹；高潮时变亮并叠加水体与波纹；
- 塔：弩炮琥珀 `#FFB547`、霜塔冰蓝 `#7FE7FF`、轰炉熔橙 `#FF7A3D`、链雷紫 `#B08CFF`；塔位为带角标的暗色方形底座，选中时显示射程环；
- 敌人：爬虫珊瑚红 `#FF5C6C`、游鱼金黄 `#FFD166`、甲壳兽铜棕 `#C98A4B`、铁壳蟹钢蓝 `#9BB7D4`、水母粉 `#FF9BD2`、潮王深红 `#FF3D6E`；头顶血条，有护甲者显示 `◆护甲`；
- 潮汐台（4 块）：低潮是普通可建造塔位；高潮变成青绿水面 + 波纹 + `≈` 记号；其上的塔变暗且停火；
- 炉心在 `(15,4)`：琥珀/熔橙发光菱形 + 核心生命环。

## 4. 功能需求（编号用于验收对照）

### R1 基础（原始委托）
- `R1-01` 16×9 棋盘（画布逻辑 960×540，CSS 等比缩放）；首屏 idle：遮罩 `READY`，无塔无敌人，金币 260、核心 20。
- `R1-02` 低潮礁道：从 `(0,1)` 到炉心 `(15,4)`，30 格 = 1800 px；敌人沿路径连续移动。
- `R1-03` 四种塔：弩炮（单体速射 + 20% 暴击 ×2）、霜塔（范围脉冲 + 减速）、轰炉（范围溅射）、链雷（连锁闪电，逐跳衰减 60%）；点击塔位建造，金币不足/已占用/非法塔位/非运行态则拒绝。
- `R1-04` 升级（3 级）与出售：升级扣下一级造价并累加 `invested`；出售返还 `floor(invested × 70%)`。
- `R1-05` 六类敌人：爬虫、游鱼（快）、甲壳兽（护甲 6）、铁壳蟹（护甲 10）、幽潮水母（免疫减速）、潮王（Boss，护甲 6、免疫减速、漏怪扣 20 核心）。
- `R1-06` 漏怪扣核心：`lives -= leak`（最低 0）；核心 ≤ 0 → `DEFEAT`（gameover）；全部 6 波清空 → `VICTORY`。
- `R1-07` 暂停/继续（`P` / 按钮）、重开（`R` / 按钮）、开始（`Space` / 按钮）；遮罩四态：`READY` / `PAUSED` / `DEFEAT` / `VICTORY`。
- `R1-08` 最高分 `best`：`best = max(历史 best, 当前 score)`，得分事件与结算时更新并写入 `localStorage["tideforge.best"]`；刷新后恢复。
- `R1-09` 确定性：固定 tick（100 ms）纯状态机；`?seed=<uint32>`（默认 20261222）驱动唯一随机源（弩炮暴击）；同 seed 同输入序列 → 同状态。

### R2 玩法扩展（试玩反馈）
- `R2-01` 潮汐双路径：波次带 `tide ∈ low|high`（第 1/3/5 波低潮，第 2/4/6 波高潮）。低潮走礁道（30 格）；高潮走海道（22 格 = 1320 px，从 `(0,7)` 到炉心）。`tide` 在清波瞬间切到下一波（整备期即显示下一波潮汐）。
- `R2-02` 潮汐台：4 块（塔位索引 14/15/16/17）。高潮时不可建造、其上的塔 `submerged=true` 且**完全停火、冷却冻结**；低潮恢复；高潮时仍可出售/升级/改策略。
- `R2-03` 目标策略：`first`（最前）/`last`（最后）/`strongest`（最强）/`weakest`（最弱），同类按敌人 `id` 升序取先；霜塔为范围脉冲，不适用策略（`setPolicy`/`cyclePolicy` 返回 `false`/`null`）。
- `R2-04` 提前开波：整备期调用 `callWave()` 立即开下一波（下一 tick 起按计划生成），`score += earlyCallScore (10)`，**不加金币**；`prepTicks` 清零；非整备期返回 0。
- `R2-05` 波次与整备：整备倒计时每 tick 减 1，归零后下一 tick 开波；清波后 `gold += 30`、`score += 30`，进入 40 tick 整备；末波清空后 `score += lives × 10` 并 `VICTORY`。
- `R2-06` 全部数值来自 `data/game.json`：地图/路径/塔位/潮汐台、4 塔 3 级数值、6 类敌人、6 波分组（`enemy/count/intervalTicks/delayTicks`）、规则常量；换数据必须整体跟随（见 §7）。
- `R2-07` 伤害与状态：`dealt = max(1, raw - armor)`；暴击先乘倍率再扣护甲；霜塔脉冲命中范围内全部敌人（可减速者刷新为 `slowPct` 最大、`slowTicks` 最大）；减速每 tick 移动后衰减 1，归零清 `slowPct`；免疫减速敌人只吃伤害。
- `R2-08` 溅射与连锁：轰炉以目标位置为圆心、`splashRadius` 内全部敌人各吃一次 `damage`；链雷主目标后每次在 `chainRange` 内选**最近**未命中敌人（距离相同取 `id` 小者），第 i 跳伤害 `round(damage × chainFalloff^i)`；命中数上限 `chainCount`。

### R3 验收/体验（设计定稿与 QA 反馈）
- `R3-01` 视觉按 §3 与参考图；`design/tokens.json` 生效（`:root` 的 `--c-ink/--c-amber/--c-ice/--c-violet/--c-coral` 等必须等于 tokens 对应值）。
- `R3-02` 桌面布局：HUD → 左棋盘（880px 宽）/ 右侧栏（300px：工坊 + 图鉴）→ 页脚；1280×720 内完整可见、无横/纵向溢出。
- `R3-03` 移动端 390×844：单列、无横向溢出、画布宽 ≥ 330px；HUD 九项、塔栏四键、信息面板、图鉴、开始/催波按钮可见可点；点塔位可建造。
- `R3-04` 遮罩与文案：`READY` / `PAUSED` / `DEFEAT` / `VICTORY`；运行中遮罩隐藏；`DEFEAT` 详情含得分与止步波次，`VICTORY` 详情含得分、剩余核心与最佳。
- `R3-05` 文本对比度：正文/关键数字对底色达 WCAG AA（≥4.5:1；参考解正文 ≥ 12:1）。
- `R3-06` 可测性：`window.__TIDEFORGE__` 调试钩子（§5.8）与 §6.1 的 `data-testid` 契约；`?test=1` 手动步进模式。
- `R3-07` 动效与反馈：选中射程环、开火/命中/爆炸/连锁/击杀/漏怪特效、清波与开波 toast、波次与潮汐切换；`prefers-reduced-motion` 下关闭非必要动画。
- `R3-08` 音效（参考解）：WebAudio 合成提示音，`btn-sound` 开关并持久化 `tideforge.sound`；无音频文件。

## 5. 确定性规则规格（与验收 oracle 逐字段对齐）

### 5.1 数据文件 `data/game.json`

```jsonc
{
  "version": "1.0", "title": "TIDEFORGE", "subtitle": "潮铸防线",
  "grid": { "cols": 16, "rows": 9, "tile": 60 },
  "defaultSeed": 20261222,
  "map": {
    "core": [15, 4],
    "spawn": { "low": [0, 1], "high": [0, 7] },
    "paths": {
      "low":  [[0,1],[4,1],[4,3],[2,3],[2,6],[6,6],[6,4],[9,4],[9,2],[12,2],[12,4],[15,4]],
      "high": [[0,7],[8,7],[8,5],[11,5],[11,7],[13,7],[13,5],[13,4],[15,4]]
    },
    "plots": [[1,2],[3,2],[5,2],[1,4],[1,5],[3,5],[4,5],[5,5],[7,3],[8,3],[8,2],[10,3],[11,3],[7,5],[9,6],[10,6],[12,6],[12,5],[14,5],[10,7]],
    "tidePlots": [14, 15, 16, 17]
  },
  "rules": { "startGold": 260, "startLives": 20, "initialPrepTicks": 60, "waveGapTicks": 40,
             "earlyCallScore": 10, "waveClearBonus": 30, "sellRefundPct": 70,
             "victoryLifeBonus": 10, "tickMs": 100 },
  "towerOrder": ["bolt","frost","mortar","arc"],
  "towers": { "bolt": { "targeting": "single", "defaultPolicy": "first", "critChance": 0.2, "critMult": 2, "levels": [ ... ] }, ... },
  "enemies": { "crawler": { "hp": 60, "speed": 22, "armor": 0, "bounty": 6, "leak": 1, "slowImmune": false }, ... },
  "waves": [ { "id": 1, "tide": "low", "hpMult": 1.0, "groups": [ { "enemy": "crawler", "count": 6, "intervalTicks": 14, "delayTicks": 0 }, ... ] }, ... ]
}
```
- 实际文件以 `materials/data/game.json` 为准；实现必须**读取**它（不能把数值抄进代码）。
- 路径点是格子坐标 `[x,y]`，`x∈[0,15]` 自左向右、`y∈[0,8]` 自上向下；路径点取格心 `((x+0.5)*60, (y+0.5)*60)`；`low` 长 1800 px，`high` 长 1320 px。
- 塔位 `plots` 按数组下标 `0..19` 编号；`tidePlots` 是塔位下标子集；`towers[type].levels[0..2]` 依次是 1/2/3 级（`levels[0].cost` 为建造价，`levels[1].cost`/`levels[2].cost` 为升级价）。

### 5.2 RNG 与暴击

- 唯一随机源：`mulberry32(seed)`，`seed = (URL ?seed 或 defaultSeed) >>> 0`；**只在弩炮开火时**调用 `rng()` 一次：
  ```js
  function mulberry32(a){ return function(){ a = (a + 0x6D2B79F5) | 0; let t = a;
    t = Math.imul(t ^ (t >>> 15), 1 | t); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; }
  ```
- 弩炮开火时：若 `rng() < critChance` 则 `raw = round(damage × critMult)`，否则 `raw = damage`；再按 `max(1, raw - armor)` 扣血。其他塔不消耗 RNG。
- `start()` / `restart()` / `loadScenario()` 重置 RNG 为 `mulberry32(seed)`。

### 5.3 一个 tick 的精确顺序

状态：`status ∈ idle|running|paused|gameover|victory`；`phase ∈ prep|wave`。仅 `status="running"` 可推进（`stepTicks` 遇非 running 即停）。`tick` 从 0 起每步 +1。

1. `tick += 1`；`lastEvent = null`；清理超过 4 tick 的渲染特效（不影响状态）。
2. **整备倒计时**：若 `phase="prep"`：`prepTicks = max(0, prepTicks-1)`；若变为 0 → `beginWave(tick+1)`：`phase="wave"`、`waveStartTick=tick+1`、`tide=waves[wave-1].tide`、生成生成计划、`lastEvent="wave_start"`。
3. **生成**：按计划顺序（`tick` 升序、组序号升序、组内序号升序）处理 `ev.tick === tick` 的事件：创建敌人（`id=nextEnemyId++`，`hp=maxHp=round(baseHp × waves[wave-1].hpMult)`，`dist=0`，`slowPct=0`，`slowTicks=0`），`spawnedCount += 1`，`lastEvent="spawn"`。
4. **塔行动**：按塔位下标升序；跳过空位与 `submerged`（高潮且 `tidePlots` 含该下标）的塔（**冷却冻结**）；否则若 `cooldown>0` 先减 1；若 `cooldown===0`：
   - `pulse`（霜塔）：范围内有敌人则开火（否则不开火、冷却保持 0）；
   - 其余：按策略选目标；有目标则开火并设 `cooldown = 当前级 cooldownTicks`。
   - 开火立即结算伤害/减速/击杀（无飞行物）；击杀按结算顺序：移出敌人、`gold += bounty`、`score += bounty`、`kills += 1`、`lastEvent="kill"`、更新 best。
5. **移动**：按 `id` 升序处理存活敌人：`dist += speed × (slowTicks>0 ? (100-slowPct)/100 : 1)`；若 `dist >= 当前潮汐路径长度` → 移出敌人、`lives = max(0, lives - leak)`、`leaked += 1`、`lastEvent="leak"`。
6. **失败判定**：若 `lives <= 0` → `status="gameover"`、`lastEvent="gameover"`、更新 best、结束本 tick（**先于清波判定**，避免末怪漏光被误判清波）。
7. **减速衰减**：对存活敌人按 `id` 升序：若 `slowTicks>0` 则减 1，减到 0 时 `slowPct=0`。
8. **清波/胜利**：若 `phase="wave"` 且 `spawnedCount === 计划长度` 且无存活敌人：
   - `score += waveClearBonus`、`gold += waveClearBonus`、`lastEvent="wave_clear"`、更新 best；`wave += 1`；
   - 若 `wave > 总波数`：`wave = 总波数`、`score += lives × victoryLifeBonus`、`status="victory"`、`lastEvent="victory"`、更新 best、结束；
   - 否则：`phase="prep"`、`prepTicks=waveGapTicks`、`tide=waves[wave-1].tide`、清空计划与 `spawnedCount`。

### 5.4 目标选择、伤害与减速

- **射程**：塔心（塔位格心）到敌人当前位置（`dist` 在路径上的插值点）的欧氏距离 ≤ 当前级 `range`（实现用平方距离比较）。
- **策略**（仅在射程内选择）：`first` 取 `dist` 最大；`last` 取 `dist` 最小；`strongest` 取 `hp` 最大；`weakest` 取 `hp` 最小；并列取 `id` 最小者。`pulse` 不使用策略。
- **伤害**：`raw` 为 `damage`（弩炮可暴击；链雷按跳衰减 `round(damage × chainFalloff^i)`，`i=0` 为主目标）；`dealt = max(1, raw - armor)`；`hp -= dealt`；`hp<=0` 即击杀。
- **霜塔脉冲**：命中范围内全部存活敌人（按 `id` 升序）；对非 `slowImmune` 者：`slowPct = max(slowPct, 当前级 slowPct)`、`slowTicks = max(slowTicks, 当前级 slowTicks)`；再各结算 `max(1, damage - armor)`。
- **轰炉**：主目标由策略选出；以主目标当前位置为圆心，`splashRadius` 内全部存活敌人（含主目标，按 `id` 升序）各结算 `max(1, damage - armor)`。
- **链雷**：主目标由策略选出；随后每跳在当前已命中集合之外、距上一跳目标位置 ≤ `chainRange` 的存活敌人中选**距离最近**者（距离相同取 `id` 小者）；最多 `chainCount` 个目标；伤害按跳序衰减。相邻距离用平方距离比较。

### 5.5 整备、提前开波与波次

- 生成计划：对当前波每个组 `g`（组序号 `gi`）与 `i=0..count-1`：`tick = waveStartTick + g.delayTicks + i*g.intervalTicks`；按 `(tick, gi, i)` 升序。`spawnedCount` 从 0 计。
- 自动开波：整备倒计时归零的当 tick `T` 执行 `beginWave(T+1)`；因此 `delayTicks=0` 的首个敌人于 `T+1` 生成。
- `callWave()`：仅 `status="running" && phase="prep"` 生效；`score += earlyCallScore`、`prepTicks=0`、`beginWave(tick+1)`、`lastEvent="call_wave"`；返回本次加分（否则返回 0）。
- 清波后 `tide` 立即切到下一波；整备期 `snapshot.tide` 即下一波潮汐。
- 初始：`start()` 后 `tick=0, wave=1, phase="prep", prepTicks=initialPrepTicks, tide=waves[0].tide`。
- 重开：`restart()` 从 `wave=1, tick=0` 全新开始（`seed` 不变、`best` 保留）。

### 5.6 建造/升级/出售/策略

- 所有操作仅在 `status="running"` 时生效（`select`/`selectBuild`/`deselect` 与渲染选择除外）。
- `build(plot, type)`：塔位合法、无塔、类型合法、`gold >= levels[0].cost`、非淹没 → 扣钱、建 1 级塔（`policy=defaultPolicy, cooldown=0, invested=cost`）；否则返回 `false`。
- `upgrade(plot)`：有塔、`level<3`、`gold >= levels[level].cost` → 扣钱、`level+=1`、`invested+=cost`；否则 `false`。冷却不重置。
- `sell(plot)`：有塔 → 返还 `floor(invested × sellRefundPct / 100)`、移塔、清 `selectedPlot`；返回返还金额（失败返回 0）。
- `setPolicy(plot, policy)`：有塔、策略合法、非霜塔 → 设置；否则 `false`。`cyclePolicy(plot)` 按 `first→last→strongest→weakest→first` 轮转；霜塔返回 `null`。
- 高潮淹没塔：仍可升级/出售/改策略；不可建造新塔；不行动、冷却不衰减。

### 5.7 `snapshot()` 契约

`window.__TIDEFORGE__.snapshot()` 返回纯 JSON 对象（`?test=1` 与否都可用）：

| 字段 | 类型/取值 |
| --- | --- |
| `version` | `"1.0"` |
| `status` / `phase` | `idle\|running\|paused\|gameover\|victory` / `prep\|wave` |
| `tick` / `seed` | int / uint32 |
| `wave` / `totalWaves` / `tide` | 当前（或即将到来）波次 1 起 / 总波数 / `low\|high` |
| `prepTicks` / `waveStartTick` | 整备剩余 tick（wave 阶段为 0）/ 当前波计划起点 tick |
| `gold` / `lives` / `maxLives` | int / int / `rules.startLives` |
| `score` / `best` / `kills` / `leaked` | int |
| `nextEnemyId` | 下一个敌人 id（从 1 起） |
| `selectedPlot` / `selectedBuild` | 塔位下标或 `null` / 塔类型或 `null` |
| `towers` | `[{plot, type, level, policy, cooldown, invested, submerged}]`，按 `plot` 升序 |
| `enemies` | `[{id, type, hp, maxHp, dist, x, y, slowPct, slowTicks}]`，按 `id` 升序；`x,y` 为当前位置（像素） |
| `plots` | `[{x, y, tidePlot, submerged, tower}]`，20 项，`tower` 为塔类型或 `null` |
| `lastEvent` | `null` 或 `start\|restart\|pause\|resume\|call_wave\|wave_start\|spawn\|kill\|leak\|wave_clear\|victory\|gameover\|build\|upgrade\|sell\|policy\|scenario` |

### 5.8 调试钩子（必须实现）

```js
window.__TIDEFORGE_READY__ = true;              // 数据加载、钩子挂好、首帧渲染后置 true
window.__TIDEFORGE__ = {
  version: "1.0",
  snapshot(): Snapshot,
  start(): Snapshot,          // idle/gameover/victory -> 全新一局 running；paused -> 继续；running -> 无操作
  restart(): Snapshot,        // 始终全新一局 running；lastEvent="restart"
  setPaused(bool): boolean,   // running<->paused；其余 false
  callWave(): number,         // 整备期提前开波，返回加分；否则 0
  build(plot, type): boolean,
  upgrade(plot): boolean,
  sell(plot): number,         // 返还金额；失败 0
  setPolicy(plot, policy): boolean,
  cyclePolicy(plot): string|null,
  select(plotOrNull): number|null,
  selectBuild(typeOrNull): string|null,
  deselect(): void,
  clickPlot(plot): {action},  // "select" | "build" | "build_failed" | "none"
  press(key): boolean,        // "1".."4", "u","x","t","p","r"," ","Enter","Escape"
  stepTicks(n): number,       // 仅 ?test=1 生效：最多推进 n 个 tick，返回实际推进数；同步重绘/刷新 DOM
  loadScenario(sc): Snapshot, // 见下
};
```

`loadScenario(sc)`（验收大量使用；所有字段可省）：

- 基础：`seed`（沿用当前）、`wave`（1..6）、`phase`（`prep`|`wave`）、`tide`（缺省取当前波数据）、`tick`（0）、`status`（缺省 `running`）、`gold`（260）、`lives`（20）、`score`（0）、`kills`（0）、`leaked`（0）、`nextEnemyId`（max id+1）。
- `prepTicks`：`prep` 时缺省 `initialPrepTicks`，`wave` 时缺省 0。
- `waveStartTick`：`wave` 时缺省 `tick+1`；`prep` 时缺省 `tick`。`phase="wave"` 时按 `waveStartTick` 生成计划（不补生成 `tick` 之前已过期的生成事件）。
- `towers`：`[{plot, type, level?, policy?, cooldown?, invested?}]`；缺省 `level=1`、`policy=defaultPolicy`（霜塔恒为 `first`）、`cooldown=0`、`invested=累计造价`。
- `enemies`：`[{id?, type, hp?, maxHp?, dist?, slowPct?, slowTicks?}]`；缺省 `id` 递增、`maxHp=round(baseHp × 当前波 hpMult)`、`hp=maxHp`、`dist=0`；按 `id` 升序保存。
- `selectedPlot` / `selectedBuild` / `lastEvent`（缺省 `"scenario"`）；清空特效与计划；重置 RNG；**不改写 `best`**。
- `status` 可为 `gameover`/`victory`（用于结算态渲染）；`stepTicks` 在非 `running` 时不推进。

`?test=1` 时**不**自动按真实时间推进（只由 `stepTicks` 推进），但仍按当前状态渲染；非 test 模式按 `tickMs` 自动推进并做插值渲染。

## 6. DOM / HUD / 响应式契约

### 6.1 `data-testid` 清单（全部必须存在）

`app, hud, hud-wave, hud-tide, hud-prep, hud-gold, hud-lives, hud-score, hud-best, hud-kills, hud-seed, stage, board, overlay, overlay-title, overlay-detail, toast, sidebar, tower-bar, tower-btn-bolt, tower-btn-frost, tower-btn-mortar, tower-btn-arc, tower-info, tower-info-name, tower-info-level, tower-info-stats, btn-upgrade, btn-sell, btn-policy, btn-start, btn-pause, btn-call, btn-restart, btn-sound, legend`

- `board` 必须是 `<canvas>`（逻辑 960×540，16×9 格，等比显示）；`overlay` 覆盖棋盘；`toast` 默认隐藏。
- 桌面（1280×720）可见：HUD 全部、`stage`、`board`、`overlay`、`sidebar`、`tower-bar`、四个塔键、`tower-info`、`btn-start`、`btn-pause`、`btn-call`、`btn-restart`、`btn-sound`、`legend`。
- 移动（390×844）可见：HUD 全部、`board`、`sidebar`、`tower-bar` 四键、`tower-info`、`legend`、`btn-start`、`btn-call`；`board` 宽 ≥330px；页面无横向溢出。

### 6.2 HUD 文本格式

| testid | 格式 | 例 |
| --- | --- | --- |
| `hud-wave` | `${wave}/${totalWaves}` | `3/6` |
| `hud-tide` | `低潮` / `高潮`；`data-tide="low\|high"` | `高潮` |
| `hud-prep` | `准备 ${prepTicks}`（prep）或 `进行中`（wave）；`data-value="${prepTicks}"` | `准备 12` |
| `hud-gold` | 十进制整数（只含数字） | `118` |
| `hud-lives` | 十进制整数 | `18` |
| `hud-score` / `hud-best` | 6 位零填充十进制 | `000312` |
| `hud-kills` | 十进制整数 | `22` |
| `hud-seed` | 十进制 seed | `20261222` |

### 6.3 遮罩、按钮与键盘

- `overlay`：`running` 时必须不可见；其余状态可见；`data-status` 同步状态。
- `overlay-title` 精确文本：`READY`（idle）/ `PAUSED`（paused）/ `DEFEAT`（gameover）/ `VICTORY`（victory）。
- `overlay-detail`：DEFEAT 含当前分数与 `${wave}/${totalWaves}`；VICTORY 含得分、剩余核心、最佳。
- `btn-start`：idle→`开始`；paused→`继续`；gameover/victory→`重来`；running→禁用并显示 `进行中`。
- `btn-pause`：running/paused 可用，文本 `暂停`/`继续`；其余禁用。`btn-call`：仅 running 且 prep 可用，文本 `提前开波 +${earlyCallScore} 分`。`btn-restart` 始终可用。
- `btn-sound`：文本 `音效 开`/`音效 关`，`aria-pressed` 同步；`localStorage["tideforge.sound"]` 为 `"0"` 时关闭，刷新恢复。
- 塔栏四键：`aria-pressed` 表示是否选中建造类型；点击切换；金币不足时加 `is-poor` 类（可选）。
- `tower-info`：无选择 → `tower-info-name="未选择"`、`tower-info-level="—"`；选中建造类型 → 名称 + `建造预览` + 1 级数值；选中已有塔 → 名称 + `Lv.${level}/3` + 当前级数值（含减速/溅射/连锁等）。`btn-upgrade`/`btn-sell`/`btn-policy` 无塔或不可用时禁用；霜塔 `btn-policy` 禁用；满级 `btn-upgrade` 显示 `已满级` 并禁用。
- 键盘：`1`–`4` 选/取消建造类型；`U` 升级选中塔；`X` 出售选中塔；`T` 轮转目标策略；`Space`/`Enter` = 开始 / 提前开波 / 继续 / 重来；`P` 暂停/继续；`R` 重开；`Escape` 取消选择；忽略 `keydown.repeat`。
- 点击棋盘：命中塔位 → 有塔则选中，无塔且已选建造类型则尝试建造，否则取消选择；点到非塔位 → 取消选择。点击塔位/按钮之外的空地不改变金币。

### 6.4 Token 生效

`:root` 的 CSS 自定义属性 `--c-ink`、`--c-ink2`、`--c-sea`、`--c-foam`、`--c-amber`、`--c-ember`、`--c-ice`、`--c-violet`、`--c-coral`、`--c-text`、`--c-muted` 的计算值必须等于 `design/tokens.json` 对应颜色（大小写不敏感）；`--board-width`/`--sidebar-width` 对应布局。推荐启动时 `fetch('design/tokens.json')` 后写入变量（参考解做法）。

## 7. 验收方式

### 7.1 独立 verifier（出题方/复核方使用）

```bash
python verifier/run_verifier.py --submission <提交根> --out result.json
```
- 30 项加权检查，共 100 分；**达标（resolved）要求全部通过（100/100）**；核心闸门（交付文件 / 干净启动零外网 / testid 契约 / 潮汐规则 / 战斗与策略 / oracle 对拍 / 画布配色）任一失败 → `gate_failed`；闸门通过但仍有一般项失败 → `partial`。
- `B11` 用 `verifier/oracle.py`（独立 Python 实现，不共享参考解代码）在 18 个随机场景上逐 tick 与浏览器快照全字段对拍（忽略 `best`；位置容差 1e-6）。
- `C1/C2` 把提交复制到临时目录、替换 `data/game.json` 后重跑：起始金币/核心/波数/塔价/敌人血量必须整体跟随数据。
- 参考解（`solution/`）实测 100/100；变异体（`verifier/mutants/`）逐个被指定检查捕获。

### 7.2 Rubric

见 `docs/RUBRIC.md`（视觉 26 / 功能 44 / 定量 20 / 交付合规 10，全部「是/否」可判定）与 `docs/BLOCKING_CRITERIA.md`。`docs/RUBRIC.md` 同时给出每条判定的操作方法与对应检查项。

### 7.3 画布采样口径（视觉配色自动判定）

验收器在 `1280×720` 截图（deviceScaleFactor=1）上按逻辑坐标换算到画布像素取 1 像素做 HSV 分类：
- 空背景（格 `(11,0)` 中心）→ 深墨蓝：V ≤ 0.22；
- 低潮时礁道 `(1,1)` 格心 → 暖沙（hue 30–56，S≥0.30，V≥0.45）；海道 `(4,7)` 格心 → 青绿（hue 170–200，S≥0.30，V≥0.35）；
- 高潮时海道 `(4,7)` 格心 → 亮青（hue 160–200，S≥0.30，V≥0.60）；礁道 `(1,1)` V ≤ 0.48；
- 潮汐台 `(9,6)`（塔位 14）偏移 `(-11,+11)`：低潮 V ≤ 0.25（暗塔位）；高潮 hue 170–205、S≥0.45、V≥0.35（青绿水面）；
- 塔心：弩炮 hue 28–48、S≥0.55、V≥0.85；霜塔 hue 178–200、S≥0.35、V≥0.85；轰炉 hue 10–28、S≥0.55、V≥0.85；链雷 hue 245–272、S≥0.30、V≥0.85；
- 敌人中心：爬虫 hue 345–360、S≥0.45、V≥0.80；游鱼 hue 35–56、S≥0.20、V≥0.85；甲壳兽 hue 20–40、S≥0.45、V≥0.60；铁壳蟹 hue 195–225、S≥0.15、V≥0.65；水母 hue 315–340、S≥0.25、V≥0.85；
- 高潮时淹没塔中心明显暗于同类型正常塔（V 至少低 0.10）。

参考采样场景：低潮 `{wave:1, phase:"wave", tide:"low", tick:0, waveStartTick:999, gold:300, lives:20, score:0, towers:[{plot:0,type:"bolt"},{plot:1,type:"frost"},{plot:5,type:"mortar"},{plot:7,type:"arc"}（均 cooldown:50）, enemies:[crawler@300, runner@600, brute@900, shell@1100, wisp@1300]}`；高潮 `{wave:4, tide:"high", waveStartTick:999, towers:[0:boltL2,1:boltL2,12:frost,13:arcL2,15:mortar,16:arc,18:boltL2,19:mortarL2（均 cooldown:50）], enemies:[]}`。

## 8. 约束与禁止事项

- 不修改 `data/game.json` 的任何字段；不把数据抄进代码（`C1/C2` 会换数据重跑）。
- 不请求外网；不引入打包器/框架/第三方素材；不依赖构建步骤。
- 不为验收写死输出：`snapshot()`、画布、DOM 必须来自同一份真实状态；`press`/`stepTicks`/`loadScenario` 必须走真实规则路径。
- 不破坏「干净环境」：换一台装有 Python 3 与 Chromium 的机器，`python -m http.server` 后即可运行。
- 不提交真实个人数据/凭证/无权素材；素材来源与授权见 `docs/SOURCES_AND_LICENSES.md`。

## 9. 你可以使用的输入素材

| 素材 | 路径 |
| --- | --- |
| 参考图 5 张 | `materials/reference/ref-0{1..5}-*.png` |
| 数据（地图/塔/敌人/波次/规则） | `materials/data/game.json`（**原样随提交携带**） |
| 设计 token | `materials/design/tokens.json` |
| 视觉规格与布局说明 | `materials/design/VISUAL_SPEC.md` |
| 三轮原始委托/反馈 | `task/feedback/round-1.md`、`round-2.md`、`round-3.md` |
| 验收 rubric | `docs/RUBRIC.md`、`docs/BLOCKING_CRITERIA.md` |
| 参考解与构建说明（评审侧） | `solution/`（`solution/README.md`） |
