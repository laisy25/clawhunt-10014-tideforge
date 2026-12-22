# 输入素材（给解题者）

本目录是 TIDEFORGE 题目的**输入素材**，与 `task/TASK.md` 一起发放；`solution/`、`verifier/`、`evidence/` 留在出题/复核侧，不随题面发放。

| 路径 | 内容 | 说明 |
| --- | --- | --- |
| `data/game.json` | 地图 / 路径 / 塔位 / 潮汐台 / 4 塔 3 级数值 / 6 类敌人 / 6 波 / 规则常量 | **唯一事实源**；随提交原样复制到 `data/game.json`，不得改字段 |
| `design/tokens.json` | 颜色 / 字体 / 布局 / 画布 / 节奏 token | 页面启动时读取并写入 `:root` CSS 变量 |
| `design/VISUAL_SPEC.md` | 版式、元素语义、配色、采样口径 | 视觉验收依据 |
| `reference/ref-01-idle.png` | 1280×720 READY 态 | 参考图 |
| `reference/ref-02-lowtide.png` | 1280×720 低潮第 3 波中局 | 参考图 |
| `reference/ref-03-hightide.png` | 1280×720 高潮第 4 波中局 | 参考图 |
| `reference/ref-04-victory.png` | 1280×720 VICTORY 态 | 参考图 |
| `reference/ref-05-mobile.png` | 390×844 @2x 移动端整页 | 参考图 |
| `render_reference.py` | 参考图生成脚本（驱动参考解、固定场景/seed） | 可重放；`python materials/render_reference.py` |
| `SHA256SUMS` | 数据 / token / 参考图哈希 | `sha256sum -c` 可核 |

## 参考图与参考解的关系

五张参考图由 `solution/` 在无头 Chromium 中按固定场景、固定 seed、`?test=1`（关闭动画、手动步进）渲染得到：画布区域逐像素可复现；HUD 文本因 Chromium 抗锯齿偶有 ±1 通道抖动（≤200 像素），不影响视觉判定。参考图不是手绘稿，而是「参考解在指定状态下的真实画面」——所以视觉目标与参考实现天然一致。

## 素材来源与授权

全部原创：数据、token、参考图、规格、题目文本均由出题方撰写/合成，无第三方素材、无真实生产数据、无个人隐私。授权覆盖 AI 模型训练、评测与改写加工，详见 `../docs/SOURCES_AND_LICENSES.md` 与 `../LICENSE-DOCS.md`。
