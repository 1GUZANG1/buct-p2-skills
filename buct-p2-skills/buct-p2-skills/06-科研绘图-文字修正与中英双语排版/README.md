# figure-label-correction-bilingual

按给定对照表修正科研图标签、完成中英双语排版的 Agent Skill。

## 适用

- 修正错拼、科学符号、单位写法（只应用给定正确文本）
- 中文 / 英文 / 中英双语图稿版本
- 长标签换行、字号自适应、占位不溢出
- 结构化 SVG（可编辑矢量）与给定位图标签框的场景

不适用：机器翻译、科学内容重设计、整套图重排版。

## 依赖

- Python 3.8+，仅标准库编辑 SVG。
- Pillow 可选：字体度量更准；位图标签替换需要 Pillow。
- PNG 预览可选：cairosvg / rsvg-convert / inkscape / resvg。

## 快速开始

```bash
python3 scripts/case_probe.py --case /input/case.json --input-dir /input
python3 scripts/fix_labels.py --case /input/case.json --out /app/output --table config/label_table.json
python3 scripts/verify_contract.py --case /input/case.json --result /app/output/result.json
```

自测：

```bash
python3 scripts/fix_labels.py --self-test
```

## 产物

| 文件 | 内容 |
|---|---|
| `corrected/<name>.svg` | 修正后的可编辑矢量图 |
| `corrected/<name>.png` | 预览（有渲染器时） |
| `label_check.csv` | 逐条标签核对（old/new/匹配/字号/行数/是否应用） |
| `label_table_used.json` | 实际使用的目标语言与对照表 |
| `result.json` | 契约输出 + 验证（几何保持、旧标签是否消失） |

## 规则

- 目标语言以案例为准：要求英文就不擅自改中文；双语按"中/英"两行。
- 只改命中的标签文字，其他图元与文字逐字不动（几何签名验证）。
- 超宽时缩字号（不低于原字号 80%）并换行，x/y 锚点保持。
- 找不到的标签明确记为 `not_found`，不静默跳过。

## 限制

- 不做翻译，只应用对照表。
- 位图替换需要案例提供标签边界框，否则只报告限制。
- 无渲染器时不产出 PNG 预览。
