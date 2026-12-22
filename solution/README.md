# TIDEFORGE 参考成品（solution）

零构建、零外网、零第三方运行期依赖的原生 Web 塔防参考实现。`index.html` + 原生 CSS/JS + 两份 JSON 数据；`python -m http.server` 即玩。

## 1. 运行

```bash
cd solution
python -m http.server 8000
# 浏览器打开 http://127.0.0.1:8000/index.html
#   ?seed=777      指定随机种子（默认 20261222）
#   ?test=1        手动步进模式（不按真实时间推进，只由 __TIDEFORGE__.stepTicks 推进）
```

- 依赖：仅 Python 3（静态服务器）与 Chromium 系浏览器；无需 npm / 构建。
- 参考解本身零第三方依赖；**测试与验证**需要 `requirements.txt`（pytest / playwright / pillow）与 Chromium。

## 2. 目录

```
solution/
├── index.html            # 唯一入口（DOM / HUD / 侧栏 / 遮罩 / toast）
├── styles.css            # 版式与主题（:root 变量由 tokens 覆盖）
├── src/engine.js         # 纯状态机：确定性 tick、塔/敌/波次/潮汐/经济/快照
├── src/render.js         # Canvas 2D 程序化渲染（地图/路径/塔/敌人/特效/射程环）
├── src/sound.js          # WebAudio 合成提示音（无音频文件）
├── src/main.js           # DOM 绑定、输入、实时循环、__TIDEFORGE__ 钩子
├── data/game.json        # 数据（与 materials/data/game.json 一致）
├── design/tokens.json    # 设计 token（与 materials/design/tokens.json 一致）
├── tests/                # pytest + Playwright 自测（63 项）
├── tools/balance_sim.mjs # 无浏览器平衡自检（Node 直接跑引擎）
├── requirements.txt / pytest.ini
└── README.md
```

## 3. 测试

```bash
cd solution
pip install -r requirements.txt
python -m playwright install chromium
python -m pytest -q          # 约 30–40 秒，63 passed
node tools/balance_sim.mjs   # 可选：无浏览器平衡自检（好打法赢 / 只守低潮输 / 空守输）
```

自测覆盖：启动与零外网、四部分/数据/token 契约、建造/升级/出售/策略、目标策略四态、溅射/连锁/护甲/暴击/减速/免疫、双路径与漏怪、潮汐淹没、整备倒计时与提前开波、清波/潮汐切换/胜利/失败、同 seed 复现、`best` 持久化、换数据重跑、HUD/遮罩/按钮/键盘/点击/触屏、桌面与移动端布局、对比度、token 生效、画布取色与参考图可复现。

## 4. 平衡与参考打法

`tools/balance_sim.mjs` 用固定脚本打法直接驱动引擎（无浏览器）：

- **混合打法**（推荐）：开局弩炮 ×2 → 高潮锚点（塔位 13 链雷、18 弩炮、19 轰炉）→ 双路霜塔（塔位 12）→ 塔位 9 弩炮、11 链雷 → 升级 13/18/19/0/1/11/12。提前开波与等待整备都能赢，**16 核心、64 击杀、3 漏怪、993 分**（等待开波为 933 分；提前开波 6 波共 +60 分）。
- **只守礁道**（只造低潮塔位）：第 2/4/6 波高潮海道漏成筛子，第 6 波失败。
- **空守**：第 3 波失败（20 核心扣光）。

设计意图：低潮塔位（含潮汐台）负责 1/3/5 波；高潮波需要塔位 13/18/19（+9/11/12）等**非潮汐台**锚点；潮汐台（14–17）是低潮期的强位，但高潮会被淹没，逼玩家做双路线规划；潮王漏过去扣 20 核心（≈ 直接输），最后一波必须认真打。

## 5. 调试钩子

`window.__TIDEFORGE__`：`snapshot / start / restart / setPaused / callWave / build / upgrade / sell / setPolicy / cyclePolicy / select / selectBuild / deselect / clickPlot / press / stepTicks / loadScenario / plotClientPoint / tileClientPoint`；`window.__TIDEFORGE_READY__` 与 `window.__TIDEFORGE_ERROR__`。完整契约见 `../task/TASK.md` §5.7–§5.8。

## 6. 与出题侧的关系

`verifier/` 是**独立**验收器（Python oracle 重写规则，不 import 参考解代码），对参考解应得 100/100 · resolved；`evidence/` 保存全部实跑输出。
