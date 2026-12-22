# TIDEFORGE 独立验收器（verifier）

> 不 import 参考解代码；规则由 `oracle.py` 独立重写。驱动提交在无头 Chromium 中跑 30 项检查（100 分，7 条闸门），逐项输出 `pass/detail`。

## 1. 用法

```bash
# 参考解（默认 --submission solution）
python verifier/run_verifier.py --submission solution --out evidence/verifier-reference.json

# 任意提交根（含 index.html 的目录；也可直接传仓库根，会自动定位 solution/）
python verifier/run_verifier.py --submission /path/to/submission --out result.json

# 变异体（约 8–12 分钟；12 个定点缺陷 + 空提交）
python verifier/mutants/apply_mutants.py --out evidence/mutants.json

# 跨浏览器冒烟（Chromium + Firefox）
python verifier/cross_browser_smoke.py
```

依赖：Python 3.11+、`playwright`（Chromium；跨浏览器另需 Firefox）、`pillow`。参考解本身零依赖。

## 2. 角色约定

- **游戏检查（A2–E5）**：检查 `--submission` 指向的游戏（默认 `solution/`）。
- **包级检查（A1、S1）**：检查本仓库（`ROOT`，即 `verifier/` 的上一级）——四部分文件、来源授权、`identify.py` 指纹、与既有交付去重。因为本单交付物是「一道题」（题包 + 参考成品），买家验收的是整个包；解题者提交只影响游戏检查。
- `--out` 写 JSON：`score / max / status / gate_failed / failed_checks / groups / checks[]`。

## 3. 30 项检查与权重

| ID | 分组 | 权重 | 闸门 | 检查内容 |
| --- | --- | --- | --- | --- |
| A1 | S | 4 | ✅ | 四部分文件齐全（task/feedback 3 轮、materials 5 图+数据+token、solution、docs、verifier、LICENSE、identify） |
| A2 | F | 4 | ✅ | 干净启动：零外网、零报错、READY、初值 260/20/1/6 |
| A3 | F | 3 | ✅ | 36 个 testid、board=canvas 960×540、overlay/toast 行为 |
| B1 | Q | 4 | | 换 `custom_data/game.json`（333/9/2 波/弩炮 45/爬虫 30 血/清波 7）重跑：HUD/塔价/波数/奖励/胜负跟随 |
| B2 | F | 5 | ✅ | 潮汐双路径（22/30 格漏怪 tick）、高潮潮汐台禁建/停火/冷却冻结、低潮恢复、清波切潮汐 |
| B3 | F | 4 | | 建造/升级/满级/出售 70% 返还/非法与暂停拒绝 |
| B4 | F | 3 | | 目标策略四态（含并列取小 id）、霜塔拒绝策略 |
| B5 | F | 5 | ✅ | 护甲下限（6 vs 10 → 1；30 vs 10 → 20；40 vs 10 → 30）、暴击（100 seed 10–32 次且可复现）、减速位移/刷新/衰减、水母/潮王免疫 |
| B6 | F | 3 | | 轰炉 70px 溅射边界；链雷 3 跳 30/18/11、护甲、上限 |
| B7 | F | 4 | | 整备倒计时开波、生成 tick、提前开波 +10 分不加金币、潮王漏怪 gameover |
| B8 | Q | 3 | | 同 seed 同操作 200 tick 快照逐字段相等；restart 重放相等 |
| B9 | F | 2 | | best 写入 localStorage、loadScenario 不降 best、刷新恢复 |
| B10 | Q | 4 | | 参考打法通关：victory/lives=16/kills=64/leaked=3/score=993/tick=876；等待整备 933 |
| B11 | Q | 7 | ✅ | 18 场景 / 602 tick 全字段对拍 + 参考打法终局对拍（独立 Python oracle） |
| B12 | Q | 2 | | 空守第 3 波失败（20 漏怪）；只守低潮第 6 波失败（17 漏怪、45 击杀） |
| C1 | F | 3 | | HUD 9 项格式、READY/PAUSED/DEFEAT/VICTORY 四态与详情 |
| C2 | F | 3 | | 按钮/键盘/点击交互（1–4/U/X/T/Space/P/R/Esc、点塔建造/选塔/点空地） |
| C3 | F | 3 | | 塔栏/信息面板三态、霜塔策略禁用、满级、策略轮转 |
| C4 | F | 2 | | 提前开波/清波/自动开波 toast；音效开关持久化 |
| D1 | V | 2 | | 1280×720 无横/纵溢出，29 项可见，棋盘/侧栏在视口内 |
| D2 | V | 3 | | 390×844 无横向溢出、棋盘 ≥330、点按建造 |
| D3 | V | 2 | | 11 个颜色 token + 字体 + 布局变量生效 |
| D4 | V | 2 | | WCAG AA 对比度（正文 17.2、muted 7.8、amber 10.8、coral 6.3、foam 14.9、sand 8.8） |
| D5 | V | 3 | | 零外部资源/无第三方素材（无 img/audio/video/字体/外部 URL） |
| E1 | V | 4 | ✅ | 背景/低潮礁道/低潮海道/高潮海道/高潮礁道/潮汐台低潮与高潮取色 |
| E2 | V | 3 | | 4 塔 + 5 敌中心色 hue/S/V |
| E3 | V | 2 | | 淹没塔变暗（轰炉 1.0→0.68；链雷 1.0→0.79） |
| E4 | V | 2 | | 选中射程环（r=150 环带 ≥40 像素、塔心 ≥20 像素） |
| E5 | V | 3 | | 参考图可复现：ref-02/ref-03 画布区域逐像素一致，HUD 抖动 ≤200 像素 |
| S1 | S | 6 | | 来源/授权（训练/评测/改写）、MIT+CC BY 4.0、identify 指纹、与 21 个既有交付 0 个相同内容文件 |

分组：V 26 / F 44 / Q 20 / S 10 = 100。闸门：A1、A2、A3、B2、B5、B11、E1。

## 4. 判定

- `resolved`：30/30（100/100）。
- `gate_failed`：任一闸门失败。
- `partial`：闸门通过但有一般项失败。
- 参考解实测 **100/100 · resolved**；12 个变异体全部被指定检查捕获；空提交（无 `index.html`）在预检被拒（exit 2）。

## 5. 设计要点

- **oracle 独立**：`oracle.py` 从零实现 tick 顺序、目标选择、暴击 RNG、护甲、减速、溅射、连锁、双路径、整备/开波/清波/胜负；`B11` 在 18 个场景上逐 tick 比较 `tick/status/phase/wave/tide/prepTicks/waveStartTick/gold/lives/score/kills/leaked/towers/enemies/plots/lastEvent`（忽略 `best`，位置容差 1e-6）。
- **换数据**：`B1` 复制提交到临时目录并替换 `data/game.json`，不是改环境变量或路由，等价于买家换数据重跑。
- **视觉**：不只看 DOM——按 `TASK.md §7.3` 的逻辑坐标在截图上取色，验证背景/路径/潮汐台/塔/敌人/淹没态；参考图与重渲染比对画布区域逐像素一致。
- **反作弊**：快照、画布、DOM 必须一致；写死结果会在 oracle 对拍、换数据、变异体与画布取色上暴露。

## 6. 已知边界

- 仅 Chromium 做全量验收；Firefox 仅冒烟（`cross_browser_smoke.py`）；WebKit 与真机不纳入。
- 参考图 HUD 文本因 Chromium 抗锯齿允许 ≤200 像素 / 通道差 ≤4 的抖动；画布区域要求逐像素一致。
- 包级检查（A1/S1）依赖仓库结构；单独把 `solution/` 拷到别处跑 verifier 时，A1/S1 仍检查原仓库（属于预期：它们验的是题包）。
