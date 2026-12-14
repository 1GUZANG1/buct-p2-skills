# SUBMISSION - 科研绘图·系列图的素材与风格统一（Figure Series Style Unifier）

## 好任务

一篇论文或一套汇报里的多张科研插图，常见问题是：同类对象画法不同、配色不统一、字体不一致；新增或替换一张图时又要重调视觉细节，整套图很难保持统一。现有工具的失败往往不是"画不出来"，而是"改着改着把科学内容也改了"：节点数变了、指示关系丢了、图例对不上了。

本题作品针对"系列图一致性保持与规则复用"：用一份显式、可复用的样式配置，把字体层级、文字颜色、线宽、类别配色、背景统一到所有图上，同时**用几何签名证明图形结构没有被改动**，并输出可继续复用的 `style_profile.json` 与 `asset_mapping.json`。

## 好作品

入口 `SKILL.md`，纯文本，SVG 用标准库 XML 编辑（不需要栅格化即可交付可编辑 SVG）：

- `scripts/unify_style.py`：发现系列 SVG → 载入样式配置（案例提供或 auto-discovery）→ 统一所有文字元素的字体族/字号层级/文字颜色 → 统一所有图元的线宽/描边 → 按显式对象映射或稳定调色板分配类别配色 → 补齐白底画布 → 写出 `unified/*.svg`，在存在渲染器时输出 PNG 预览 → 生成样式配置、素材映射、逐文件变更记录 → 用几何签名前后对比验证"图形与文字未变"。
- `scripts/svg_utils.py`：SVG 解析/文本操作/几何签名/渲染器探测/字体发现/契约映射。
- `scripts/case_probe.py` / `scripts/verify_contract.py`：输入盘点与契约校验。

关键设计：

1. **只改样式，不动几何**：样式属性（font-family/size/fill/stroke/stroke-width）之外不碰任何 `d/x/y/cx/cy/points`，并用前后几何签名相等作为硬验证项。
2. **配色映射确定性**：显式 `asset_mapping.json`（对象名 → 颜色/素材）优先；没有显式映射时按"首次出现顺序 → 调色板"做稳定映射，保证同一原色在系列图之间映射到同一新色。
3. **可复用产物**：样式配置与素材映射独立成文件，新增图直接复用同一规则。
4. **诚实回退**：PNG 预览需要 cairosvg/rsvg-convert/inkscape/resvg；没有渲染器时如实记录限制，不伪造预览。

## 好效果

用两张合成 SVG（不同字体族、不同字号、不同线宽、不同填充色）自测：

- 字体族从 `["Arial", "Times New Roman"]` 统一为 `["Arial"]`；
- 文字颜色、线宽、类别配色统一到配置值，逐文件变更数写入 `changes_report.json`；
- 几何签名前后一致（`geometry_preserved=true`）、文字内容不变（`texts_preserved=true`）；
- 输出 `style_profile.json` 与 `asset_mapping.json` 作为可复用产物，`result.json` 映射出 `figures/style_config/asset_mapping/verification` 四个契约字段。

限制（如实）：自测为合成图，不是平台隐藏案例；本机无 SVG 渲染器，PNG 预览路径未在本地跑通（脚本会如实报告）；只处理结构化 SVG，纯位图输入需要生图模型，本作品不做伪造编辑；无法判断"顶刊风格"这类主观标准，只执行给定的显式样式规则。
