---
name: figure-label-correction-bilingual
description: Correct scientific figure labels from an explicit correction / bilingual table - fix misspellings and units, apply the requested language version (zh / en / bilingual), shrink or wrap text so it fits its original footprint, and keep every non-target graphic and relation byte-identical. Emits the corrected editable figures, a per-label verification table and result.json. Use whenever a case asks for label text fixes, unit/symbol corrections or Chinese-English bilingual figure typography.
---

# Figure Label Correction and Bilingual Typesetting

## Quick start (copy-paste)

> 以下命令在技能目录内执行（技能挂载在 `/skills/weekly-skill`）。若你的技能目录不同，把第一行 `cd` 换成实际路径。

```bash
cd /skills/weekly-skill
python3 scripts/case_probe.py --case /input/case.json --input-dir /input
python3 scripts/fix_labels.py --case /input/case.json --out /app/output
python3 scripts/verify_contract.py --case /input/case.json --result /app/output/result.json
```

Only the labels named in the table may change. Everything else in the figure must survive untouched.

## Non-negotiable rules

1. **Read the case and the table first.** Run `python3 scripts/case_probe.py`; read `task.md`, the figure files, the correction/bilingual table and the font requirements.
2. **Apply only supplied text.** No machine translation: use exactly the case's correct text / bilingual pair. Never drop scientific qualifiers to shorten a label.
3. **Language version is explicit** (zh / en / bilingual). When the case says English, do not translate to Chinese just because the prompt is Chinese.
4. **Fit, don't overflow**: if the replacement is wider than the original footprint, shrink the font (never below ~6 pt) and/or wrap into lines with proper line spacing; keep x/y anchoring.
5. **Preserve non-target graphics**: geometry signatures (shape count + coordinates) must be unchanged; no recolouring, no re-layout of other elements.
6. **Verify per label**: `label_check.csv` records old, new, match type, font-size change, line count, applied flag; report `not_found` honestly.
7. **Raster figures** can only be edited when the case supplies label bounding boxes; otherwise report the limitation instead of faking an edit.
8. **Contract first**: `result.json` carries the exact `case_id` and every `output_contract` field.
9. **Budget**: <=64 model requests, 900 s.

> `config/label_table.json` 只是模板：案例自带对照表时脚本会自动发现；只有需要你整理/归一化对照表时才写到 `/app/work/label_table.json` 并用 `--table` 传入（不要传模板本身）。

## Procedure

### Step 1 - Probe (1 request)
```bash
python3 scripts/case_probe.py --case /input/case.json --input-dir /input
```
Locate SVG figures, the label correction table, target language and font requirement.

### Step 2 - Apply corrections
```bash
python3 scripts/fix_labels.py --case /input/case.json --out /app/output
```
(If the case ships the table under `/input`, it is auto-discovered; the `--table` flag lets you point at a normalised copy.)
Writes `corrected/<name>.svg` (+ `.png` when a renderer exists), `label_check.csv`, `label_table_used.json`, `result.json`.

### Step 3 - Read the verification
- every requested label has `applied: true` (or is listed as `not_found` with a reason);
- `shapes_preserved: true`;
- old label text no longer appears in the corrected SVG;
- bilingual labels contain both lines in the right order.

### Step 4 - Verify the contract
```bash
python3 scripts/verify_contract.py --case /input/case.json --result /app/output/result.json
```

### Step 5 - Final self-check
- target language matches the case requirement exactly;
- non-target text unchanged (compare with the original figure);
- text files only; no credentials.

## Output shape

```json
{
  "case_id": "...",
  "status": "completed | partial | failed",
  "artifacts": [{"path": "corrected/fig.svg", "kind": "corrected_figure", "format": "svg"}],
  "figures": ["corrected/fig.svg", "corrected/fig.png"],
  "labels": [{"file": "fig", "old": "Mitochodria", "new": "线粒体 / Mitochondria",
              "match": "exact", "font_size_before": 14.0, "font_size_after": 11.2,
              "lines": 2, "applied": true}],
  "target_language": "both",
  "evidence": {"verification": {"applied": 2, "not_found": 0, "shapes_preserved": true}},
  "uncertainty": "...", "limitations": "...", "change_records": [],
  "contract_fields": {"<declared field>": "..."}
}
```

## Failure handling

| Situation | Action |
|---|---|
| No label table found | Report `failed` with the files discovered; do not invent translations. |
| Label not present in the figure | Log `not_found`; report it instead of silently skipping. |
| Replacement much longer | Shrink font to fit and/or wrap; if still overflowing, reduce further and note it in the row. |
| No SVG renderer | Deliver the corrected SVG, record the PNG-preview limitation. |
| Raster figure without boxes | Report that box coordinates are required; do not guess positions. |
| Non-target geometry changed | Revert and restrict edits to text elements; rerun. |

## Files

- `scripts/fix_labels.py` - label table application, fitting/wrapping, verification (`--self-test`).
- `scripts/svg_utils.py` - SVG parsing/editing, renderers, font discovery, contract glue.
- `scripts/case_probe.py`, `scripts/verify_contract.py` - shared tools.
- `config/label_table.json` - correction / bilingual table template.
- `examples/minimal_example.md` - synthetic bilingual example.
