# figure-series-style-unifier

把一组科研插图统一到同一套视觉规则，并证明科学内容未被改动的 Agent Skill。

## 适用

- 系列图风格统一：字体族/字号层级、文字颜色、线宽、类别配色、背景
- 输出可复用的样式配置与素材（对象）映射
- 新增/替换图稿时沿用已确认规则
- 结构化 SVG 图稿（可编辑矢量）

不适用：纯位图生成、重新设计科学内容、主观"顶刊风格"判断。

## 依赖

- Python 3.8+，仅标准库（SVG 用 `xml.etree`）。
- PNG 预览可选：cairosvg，或系统命令 `rsvg-convert`/`inkscape`/`resvg`；都没有时如实记录限制。

## 快速开始

```bash
python3 scripts/case_probe.py --case /input/case.json --input-dir /input
python3 scripts/unify_style.py --case /input/case.json --out /app/output --style config/style_profile.json
python3 scripts/verify_contract.py --case /input/case.json --result /app/output/result.json
```

自测：

```bash
python3 scripts/unify_style.py --self-test
```

## 产物

| 文件 | 内容 |
|---|---|
| `unified/<name>.svg` | 统一后的可编辑矢量图 |
| `unified/<name>.png` | 预览（有渲染器时） |
| `style_profile.json` | 可复用样式配置（实际生效值） |
| `asset_mapping.json` | 对象 → 颜色/素材映射 |
| `changes_report.json` | 逐文件、逐元素变更记录 |
| `result.json` | 契约输出 + 验证（几何/文字是否保持） |

## 验证

- `geometry_preserved`：前后形状数量与坐标签名完全一致（允许补白底画布 +1）；
- `texts_preserved`：文字内容逐字一致；
- 字体族集合收敛到配置值；
- 每个变更项都可在 `changes_report.json` 中回溯。

## 限制

- 只改样式属性，不改图形结构；无法在纯位图上做确定性统一。
- 无渲染器时不产出 PNG，限制会写进 `result.json`。
- 类别配色只按显式映射或稳定调色板分配，不做语义推断。
