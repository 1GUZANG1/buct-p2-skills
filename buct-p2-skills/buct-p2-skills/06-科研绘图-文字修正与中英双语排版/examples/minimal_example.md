# Minimal example (synthetic, not a real case answer)

> 自造合成 SVG 与对照表，仅演示调用方式与产物形态，不是平台隐藏案例答案。

## 合成输入

`/input/fig.svg`（节选，含错误拼写与不规范单位）：

```xml
<svg xmlns="http://www.w3.org/2000/svg" width="320" height="160">
  <rect x="0" y="0" width="100%" height="100%" fill="#ffffff"/>
  <text x="10" y="25" font-family="Arial" font-size="14">Mitochodria</text>
  <text x="10" y="50" font-family="Arial" font-size="10">5 umol/L</text>
  <circle cx="200" cy="80" r="20" fill="#0072B2"/>
</svg>
```

`/input/label_table.json`：

```json
{"target_language": "both",
 "labels": [{"old": "Mitochodria", "zh": "线粒体", "en": "Mitochondria"},
            {"old": "5 umol/L", "zh": "5 μmol/L", "en": "5 μmol/L"}]}
```

## 调用

```bash
python3 scripts/case_probe.py --case /input/case.json --input-dir /input
python3 scripts/fix_labels.py --case /input/case.json --out /app/output
python3 scripts/verify_contract.py --case /input/case.json --result /app/output/result.json
```

## 示意输出（真实运行得到，缩略）

`corrected/fig.svg` 中的标签变为：

```xml
<text x="10" y="25" font-family="Arial" font-size="11.2"><tspan x="10">线粒体</tspan><tspan x="10" dy="1.2em">Mitochondria</tspan></text>
<text x="10" y="50" font-family="Arial" font-size="10.0">5 μmol/L</text>
```

`label_check.csv` 逐条记录 old/new/匹配方式/字号变化/行数/是否应用；`circle`、坐标与其余文字逐字未变。
