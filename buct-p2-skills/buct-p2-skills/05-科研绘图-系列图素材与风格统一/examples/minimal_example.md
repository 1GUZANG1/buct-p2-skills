# Minimal example (synthetic, not a real case answer)

> 自造的两张合成 SVG，仅演示调用方式与产物形态，不是平台隐藏案例答案。

## 合成输入

`/input/fig1.svg`（节选，用 Times New Roman、字号 16/10、线宽 3）：

```xml
<svg xmlns="http://www.w3.org/2000/svg" width="200" height="120">
  <rect x="0" y="0" width="100%" height="100%" fill="#ffffff"/>
  <text x="10" y="20" font-family="Times New Roman" font-size="16" fill="#ff0000">Figure 1</text>
  <text x="10" y="50" font-family="Times New Roman" font-size="10" fill="#333333">cell</text>
  <circle id="cell-A" cx="60" cy="80" r="10" fill="#abcdef" stroke="#000000" stroke-width="3"/>
</svg>
```

`/input/fig2.svg` 用 Arial、字号 14/线宽 1。`/input/style_profile.json` 指定 Arial + 统一线宽 1.2 + 两色调色板。

## 调用

```bash
python3 scripts/case_probe.py --case /input/case.json --input-dir /input
python3 scripts/unify_style.py --case /input/case.json --out /app/output --style config/style_profile.json
python3 scripts/verify_contract.py --case /input/case.json --result /app/output/result.json
```

## 示意输出（真实运行得到，缩略）

```text
{
  "status": "completed",
  "figures": 2,
  "fonts_before": ["Arial", "Times New Roman"],
  "fonts_after": ["Arial"],
  "geometry_preserved": true,
  "texts_preserved": true
}
```

`unified/fig1.svg` 中的字体族/字号/线宽/填充被统一，但 `circle` 的 `cx/cy/r` 与 `text` 内容逐字保持；`style_profile.json`、`asset_mapping.json`、`changes_report.json` 可直接复用到新图。
