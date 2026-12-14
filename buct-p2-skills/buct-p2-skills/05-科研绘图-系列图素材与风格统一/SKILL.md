---
name: figure-series-style-unifier
description: Unify the visual style of a series of scientific figures - one reusable style profile for font family/size hierarchy, text colour, stroke width, category palette and background, applied across every editable SVG while proving the drawing geometry and label text are unchanged. Also emits the reusable style configuration and the asset-to-object mapping so newly added or replaced figures follow the same rules. Use whenever a case asks for consistent figure series style, palette/font unification or reusable figure style configs.
---

# Figure Series Style Unifier

## Quick start (copy-paste)

> 以下命令在技能目录内执行（技能挂载在 `/skills/weekly-skill`）。若你的技能目录不同，把第一行 `cd` 换成实际路径。

```bash
cd /skills/weekly-skill
python3 scripts/case_probe.py --case /input/case.json --input-dir /input
python3 scripts/unify_style.py --case /input/case.json --out /app/output
python3 scripts/verify_contract.py --case /input/case.json --result /app/output/result.json
```

Consistency is a property of the whole series: one profile, applied everywhere, with proof that nothing scientific moved.

## Non-negotiable rules

1. **Read the case first.** Read `task.md`, `/input/case.json`, the figure files, the object descriptions and the reference style. Run `python3 scripts/case_probe.py`.
2. **Only style attributes may change.** Font family/size, text colour, stroke width, category palette, background. Do **not** change paths, coordinates, geometry, node counts, labels or scientific content.
3. **Prove it.** Compare geometry signatures (shape counts + coordinates + text counts) before and after for every figure; report `geometry_preserved` and `texts_preserved`.
4. **Explicit mapping wins.** Object -> colour/asset mapping is applied by element `id`/`class`/`data-name` (or documented label match); never guess scientific category assignments.
5. **Write editable SVG.** The main deliverable is the editable SVG plus a PNG preview. Previews need a renderer (cairosvg / rsvg-convert / inkscape / resvg); if none exists, say so instead of faking a preview.
6. **Emit reusable outputs**: `style_profile.json` and `asset_mapping.json` must be usable for the next new/replaced figure in the series.
7. **Contract first**: `result.json` has the exact `case_id` and every `output_contract` field.
8. **Budget**: <=64 model requests, 900 s. One pass of the script; fix the profile, rerun.

> `config/style_profile.json` 只是模板：案例自带样式要求时，把模板复制到 `/app/work/style_profile.json` 按案例改好再传入 `--style`；否则省略 `--style`（脚本会自动读取 `/input` 中的样式文件或使用默认值）。

## Procedure

### Step 1 - Probe (1 request)
```bash
python3 scripts/case_probe.py --case /input/case.json --input-dir /input
```
Find the SVG figures, style requirements and object/asset descriptions.

### Step 2 - Encode the style profile (recommended)
`config/style_profile.json`:
```json
{"font_family": "Arial", "base_font_size": 10, "title_ratio": 1.6,
 "text_color": "#1a1a1a", "stroke_width": 1.2, "background": "#ffffff",
 "palette": ["#0072B2", "#D55E00", "#009E73"], "enforce_palette": true}
```
Object mapping goes into `config/asset_mapping.json`:
```json
{"objects": {"<object name>": {"color": "#0072B2", "asset": "<asset id>"}}}
```
If the case supplies these files, the script auto-discovers them.

### Step 3 - Unify
```bash
python3 scripts/unify_style.py --case /input/case.json --out /app/output \
 
```
Writes `unified/<name>.svg` (+ `.png` if a renderer exists), `style_profile.json`, `asset_mapping.json`, `changes_report.json`, `result.json`.

### Step 4 - Check the verification block
- `geometry_preserved: true` for every figure; if false, revert and inspect what changed;
- number of distinct font families decreased and matches the profile;
- PNG preview written or the limitation is recorded.

### Step 5 - Verify the contract
```bash
python3 scripts/verify_contract.py --case /input/case.json --result /app/output/result.json
```

### Step 6 - Final self-check
- unified SVGs open as valid XML; text labels unchanged;
- style config + asset mapping are standalone and reusable;
- text files only; no credentials.

## Output shape

```json
{
  "case_id": "...",
  "status": "completed | partial | failed",
  "artifacts": [{"path": "unified/fig1.svg", "kind": "unified_figure", "format": "svg"}],
  "figures": ["unified/fig1.svg", "unified/fig1.png"],
  "style_profile": {"font_family": "Arial", "palette": ["#0072B2"]},
  "asset_mapping": {"objects": {"<obj>": {"color": "#0072B2"}}},
  "changes": [{"file": "fig1", "n_changes": 12, "geometry_preserved": true}],
  "evidence": {"verification": {"geometry_preserved": true, "texts_preserved": true, "png_preview": true}},
  "uncertainty": "...", "limitations": "...", "change_records": [],
  "contract_fields": {"<declared field>": "..."}
}
```

## Failure handling

| Situation | Action |
|---|---|
| No SVG in the case | Report `failed` honestly; raster figures need an image model - do not fake an edit. |
| Case supplies the style as text/prose | Translate it into the profile JSON yourself, then run the script. |
| A figure fails to parse | Report the file and error; other figures still get processed. |
| Geometry check fails | Inspect `changes_report.json`; restrict edits to style attributes only, rerun. |
| No PNG renderer | Deliver SVG and record the preview limitation. |
| Palette mapping ambiguous | Only apply explicit mapping; unknown colours stay unchanged and are logged. |

## Files

- `scripts/unify_style.py` - style pass + geometry preservation proof (`--self-test`).
- `scripts/svg_utils.py` - SVG parsing/editing, renderers, fonts, contract glue.
- `scripts/case_probe.py`, `scripts/verify_contract.py` - shared tools.
- `config/style_profile.json`, `config/asset_mapping.json` - reusable templates.
- `examples/minimal_example.md` - synthetic two-figure series example.
