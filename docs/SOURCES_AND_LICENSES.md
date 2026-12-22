# 素材来源与授权（SOURCES_AND_LICENSES）

> 结论：**本交付包全部原创**——题目文本、数据、设计 token、参考图、参考实现、rubric、oracle、verifier、测试与证据均由出题方（laisy25 / ClawHunt #10014 投标方）撰写或由参考实现合成；**零第三方素材、零真实生产数据、零个人隐私、零有效凭证**。授权覆盖 AI 模型训练、评测与改写加工。

## 1. 逐项来源

| 交付物 | 来源 | 生成/获取方式 | 授权 |
| --- | --- | --- | --- |
| `task/TASK.md`、`task/feedback/round-1..3.md` | 原创（脱敏虚构委托） | 手写；委托方「潮铸工坊」为虚构工作室，无真实客户/个人信息 | CC BY 4.0（`LICENSE-DOCS.md`） |
| `materials/data/game.json` | 原创虚构数据 | 手写；地图/路径/塔位/潮汐台/塔/敌人/波次/规则均为原创设计，无真实生产数据 | CC0-1.0 |
| `materials/design/tokens.json` | 原创 | 手写 | CC0-1.0 |
| `materials/design/VISUAL_SPEC.md` | 原创 | 手写 | CC BY 4.0 |
| `materials/reference/ref-0{1..5}-*.png` | 原创合成 | `python materials/render_reference.py` 驱动参考解在固定场景/seed 下渲染（不是外部图片/手绘素材） | CC0-1.0 |
| `materials/render_reference.py` | 原创 | 手写 | MIT |
| `solution/**`（`index.html`、`styles.css`、`src/*.js`、`tests/`、`tools/`） | 原创 | 手写；零第三方运行期依赖；图形全部 Canvas/CSS/内联 SVG 自绘；音效 WebAudio 合成（无音频文件）；字体只用系统字体栈（未内嵌/未下载字体） | MIT（`LICENSE`） |
| `verifier/**`（`oracle.py`、`scenarios.py`、`run_verifier.py`、`mutants/`、`cross_browser_smoke.py`） | 原创 | 手写；独立于参考解（不 import 参考解代码） | MIT |
| `docs/**`、`README.md`、`identify.py`、`tests/cross_check.py` | 原创 | 手写 | CC BY 4.0 / MIT（按文件） |
| `evidence/**` | 原创实跑输出 | 由测试/verifier/变异体/跨浏览器/参考图脚本生成 | CC0-1.0 |

## 1.1 逐素材授权清单（文件名 → 作者/来源 → 许可证 → 训练/评测/改写）

> 供验收 4 逐行核对：每一行都可直接打开文件；「允许」列为「是」即覆盖 AI 模型训练、评测与改写加工。

| 文件 / 目录 | 作者 / 来源 | 许可证 | 允许训练 | 允许评测 | 允许改写 |
| --- | --- | --- | --- | --- | --- |
| `task/TASK.md`、`task/feedback/round-1..3.md` | 原创（laisy25 / #10014，虚构委托「潮铸工坊」） | CC BY 4.0 | 是 | 是 | 是 |
| `materials/data/game.json` | 原创虚构（无真实数据） | CC0-1.0 | 是 | 是 | 是 |
| `materials/design/tokens.json` | 原创 | CC0-1.0 | 是 | 是 | 是 |
| `materials/design/VISUAL_SPEC.md` | 原创 | CC BY 4.0 | 是 | 是 | 是 |
| `materials/reference/ref-01-idle.png` | 原创合成（参考解渲染） | CC0-1.0 | 是 | 是 | 是 |
| `materials/reference/ref-02-lowtide.png` | 原创合成（参考解渲染） | CC0-1.0 | 是 | 是 | 是 |
| `materials/reference/ref-03-hightide.png` | 原创合成（参考解渲染） | CC0-1.0 | 是 | 是 | 是 |
| `materials/reference/ref-04-victory.png` | 原创合成（参考解渲染） | CC0-1.0 | 是 | 是 | 是 |
| `materials/reference/ref-05-mobile.png` | 原创合成（参考解渲染） | CC0-1.0 | 是 | 是 | 是 |
| `materials/render_reference.py`、`materials/README.md`、`materials/SHA256SUMS` | 原创 | MIT / CC BY 4.0 | 是 | 是 | 是 |
| `solution/index.html`、`solution/styles.css`、`solution/src/*.js`、`solution/data/*`、`solution/design/*` | 原创（零第三方运行期依赖；图形自绘、音效 WebAudio 合成） | MIT | 是 | 是 | 是 |
| `solution/tests/**`、`solution/tools/balance_sim.mjs`、`solution/README.md` | 原创 | MIT / CC BY 4.0 | 是 | 是 | 是 |
| `verifier/**`（`oracle.py`、`run_verifier.py`、`scenarios.py`、`mutants/`、`cross_browser_smoke.py`） | 原创（独立实现，不 import 参考解） | MIT | 是 | 是 | 是 |
| `docs/**`、`README.md`、`verify_all.py`、`identify.py` | 原创 | CC BY 4.0 / MIT | 是 | 是 | 是 |
| `evidence/**` | 原创实跑输出（由上述脚本生成） | CC0-1.0 | 是 | 是 | 是 |
| `LICENSE`、`LICENSE-DOCS.md` | 原创许可文本 | MIT / CC BY 4.0 | 是 | 是 | 是 |

- **零第三方素材**：上表不含任何第三方图片、图标、字体文件、音频、模型、数据集或代码库；字体仅使用系统字体栈（未内嵌、未下载）。
- **零真实数据**：`game.json` 的地图、数值、波次、名称均为虚构原创；无真实生产数据、个人隐私、有效凭证或无权对外交付的第三方内容。

## 2. 第三方与合规声明

- **无第三方图片、图标、字体文件、音频、模型、数据集、代码库**；`package.json`/`node_modules` 均不存在于本包。
- **无真实生产数据、无个人隐私、无有效凭证、无未授权内容**；所有名称、数值、文案均为虚构原创。
- **无外部 URL 运行期请求**：参考解仅加载同源 `data/game.json`、`design/tokens.json` 与本地脚本/样式；测试与 verifier 只访问本机回环地址。
- **未使用任何开源/购买素材**；若后续复核需要引用外部素材，须另附来源与许可证，本包当前不需要。
- **参考图与参考解同源**：`materials/reference/*.png` 是参考解在指定场景下的截图（画布区域逐像素可复现；HUD 文本抗锯齿允许 ±1 通道抖动），因此不涉及「参考图授权」问题。

## 3. 授权范围

- 代码（`solution/`、`verifier/`、`materials/render_reference.py`、`identify.py` 等）：**MIT**，见 `LICENSE`。
- 文档与题目文本（`task/`、`docs/`、`README.md`、`materials/README.md`、`materials/design/VISUAL_SPEC.md`）：**CC BY 4.0**，见 `LICENSE-DOCS.md`。
- 数据、token、参考图、证据（`materials/data/`、`materials/design/tokens.json`、`materials/reference/`、`evidence/`）：**CC0-1.0**（公有领域贡献）。
- 以上授权**明确覆盖**：AI 模型训练、AI 评测/基准测试、改写加工与再分发（含商业与非商业用途），无需另行取得许可；署名（MIT/CC BY 4.0 要求处）保留 `laisy25 / ClawHunt #10014`。

## 4. 可追溯与核验

- `materials/SHA256SUMS`：数据 / token / 5 张参考图哈希（`sha256sum -c` 可核；Windows 可用 `Get-FileHash`）。
- `evidence/sha256sums.txt`：参考解、verifier、文档、证据的哈希清单（52 个交付文件）。
- `identify.py`：题包指纹（关键文件 SHA-256 + 指纹串），用于去重与版本核对；`python identify.py --list` 输出全部内容文件哈希（可导入的核对清单），`--compare <dir>` 可与另一题包逐文件比对。
- `tests/cross_check.py`：与同工作区既有交付（`clawhunt-10047` 贪吃蛇、`clawhunt-12309` 产品短片、`clawhunt-10718` 数据看板、`clawhunt-11679` 日落数据动画、`clawhunt-8246..8255` 等共 21 个）逐文件比对，内容文件 0 个相同；本包场景（塔防）、数据、规则、文案、素材、代码均为原创，无复用。
  - 去重语料边界（如实）：平台**全量**题目清单在本机不可得；本包以「同工作区 21 个既有交付 + `identify.py --list` 全量哈希清单」作为可复核语料，并给出可导入的哈希清单（`evidence/identify.txt`）与比对报告（`evidence/cross-check.txt`）。评审方如需扩大语料，运行 `python identify.py --compare <另一题包目录>` 或 `python solution/tests/cross_check.py --siblings <dir1> <dir2>` 即可逐文件比对。
  - 21 个比对样本（`evidence/cross-check.txt` 逐行列出文件数与相同数）：`clawhunt-10047`、`clawhunt-10718`、`clawhunt-10964`、`clawhunt-11223`、`clawhunt-11345`、`clawhunt-11679`、`clawhunt-12309`、`clawhunt-12870`、`clawhunt-2630`、`clawhunt-2816`、`clawhunt-8246`、`clawhunt-8247`、`clawhunt-8248`、`clawhunt-8249`、`clawhunt-8250`、`clawhunt-8251`、`clawhunt-8252`、`clawhunt-8253`、`clawhunt-8254`、`clawhunt-8255`、`clawhunt-8439`。
  - 比对命令与输出：`python solution/tests/cross_check.py --out evidence/cross-check.txt`（退出码 0；末尾 `identical content files: 0`）；`python identify.py --compare ../clawhunt-10047`（输出 `same path+hash` 与 `identical hashes anywhere`）。
  - 平台可见题面/关键词清单（供人工检索核对）：`TIDEFORGE`、`潮铸防线`、`塔防`、`潮汐`、`双路径`、`礁道`、`海道`、`潮汐台`、`链雷`、`轰炉`、`霜塔`、`弩炮`、`潮王`、`蚀潮`、`tidePlots`、`earlyCallScore`、`__TIDEFORGE__`。若平台侧检索到同题面/同关键词/同指纹的重复交付，按 `README.md` §7 修改边界处理（0.1 人日/轮差异化改写，或按新单评估）。
  - 范围外声明：本包不声称对平台**全量**题库的唯一性（语料不可得）；可复核的唯一性主张限定为「同工作区 21 个既有交付 + 本包 `identify.py` 指纹/哈希清单」；交接核验方式为评审方按上述命令扩展语料复跑，若发现重复以比对输出为准。
- `verify_all.py`：一键校验（环境版本 → pytest → verifier → 平衡 → 指纹 → 去重；`--with-mutants`/`--with-browser` 追加变异体与跨浏览器），输出 `evidence/verify-all.txt`。

## 5. 验证环境（实测）

| 项 | 版本/说明 |
| --- | --- |
| OS | Windows 11 x64 |
| Python | 3.14.0 |
| Node.js | v24.14.0（仅 `tools/balance_sim.mjs` / 构建脚本使用） |
| pytest | 9.2.0 |
| Playwright | 1.62（Chromium 1234、Firefox 1538） |
| Pillow | 11+ |
| 参考解运行期 | 仅浏览器；零第三方依赖 |

- **Linux/macOS 未实跑**：参考解为纯静态前端（跨平台），verifier 为纯 Python；按 `README.md` 命令可在任意装有 Python 3 + Chromium 的环境复跑。跨浏览器仅做 Chromium 全量 + Firefox 冒烟（`verifier/cross_browser_smoke.py`），WebKit 与真机不纳入。
