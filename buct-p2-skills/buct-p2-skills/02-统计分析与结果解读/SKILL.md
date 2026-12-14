---
name: research-statistics-and-interpretation
description: Run a defensible statistical analysis on messy research tables - clean missing/duplicate/outlier handling, choose tests from distribution and design, report effect sizes with 95% confidence intervals, Holm-correct multiple comparisons and translate results into research language. Use whenever a case asks for descriptive statistics, group comparisons, correlations, hypothesis tests or result interpretation on research data.
---

# Research Statistics and Interpretation

## Quick start (copy-paste)

> 以下命令在技能目录内执行（技能挂载在 `/skills/weekly-skill`）。若你的技能目录不同，把第一行 `cd` 换成实际路径。

```bash
cd /skills/weekly-skill
python3 scripts/case_probe.py --case /input/case.json --input-dir /input
python3 scripts/stats_analysis.py --case /input/case.json --out /app/output
python3 scripts/verify_contract.py --case /input/case.json --result /app/output/result.json
```

Produce numbers a reviewer can recompute plus an interpretation a researcher can act on. Never present a p value without the effect size, the interval and the method choice.

## Non-negotiable rules

1. **Read before computing.** Read `task.md`, `/input/case.json` and every material (dictionary, data tables, SQLite databases). Run `python3 scripts/case_probe.py` first.
2. **State the plan, then run it.** Encode grouping/outcome/target choices in `config/analysis_plan.json`; if absent the engine infers a plan and records that it did.
3. **Report the handling of missing, duplicates and outliers** - never silently drop rows. Exact duplicate rows are counted and reported; this skill does not delete them by default because real datasets (e.g. Iris) contain legitimate ties.
4. **Method follows design.** Screen normality and sample size; use Welch t / ANOVA only when the screen passes and n>=20, otherwise rank-based Mann-Whitney / Kruskal-Wallis. Record `choice_reason` for every test.
5. **Effect size + 95% CI always.** Cohen's d (Hedges corrected), eta-squared / epsilon-squared, rank-biserial, Pearson r with Fisher-z CI, or OLS slope CI.
6. **Multiple comparisons corrected** with Holm; report both raw and adjusted p.
7. **Numbers must be recomputable** from `analysis_data.csv` with the shipped script; `results_table.md` and `result.json` carry the same values.
8. **Contract first**: `result.json` must contain the exact `case_id` and every field listed in `output_contract`.
9. **Budget**: <=64 model requests, 900 s. Prefer the shipped scripts; do not re-derive statistics by hand.

> `config/analysis_plan.json` 只是模板：只有案例明确给出分组/结局变量时才复制到 `/app/work/analysis_plan.json` 填写并传入；否则省略 `--plan`（引擎会按实际列自动推断并做字段校验）。

## Procedure

### Step 1 - Probe (1 request)
```bash
python3 scripts/case_probe.py --case /input/case.json --input-dir /input
```
Read `task.md`, the data dictionary and case constraints. Note the scientific question (group difference / association / regression) and units.

### Step 2 - Encode the plan (only if the case states the question)
Write `config/analysis_plan.json` (template in the package) with the exposed fields:
```json
{"table": "iris", "group": "species", "outcomes": ["petal_length"], "alpha": 0.05, "corrections": true}
```
`table` selects a SQLite table or file; `group` is the categorical factor; `outcomes` are numeric responses; `regression_target` is optional. Skip if unclear - the engine's inferred plan is written to `result.json.analysis_plan`.

### Step 3 - Analyse
```bash
python3 scripts/stats_analysis.py --case /input/case.json --out /app/output
```
Expected stdout: JSON with `status`, `table`, `rows`, `comparisons`.

### Step 4 - Verify the contract
```bash
python3 scripts/verify_contract.py --case /input/case.json --result /app/output/result.json
```
If a declared field is missing, add it to `result.json` yourself (map it to the matching artifact) and rerun.

### Step 5 - Sanity-check the numbers (1 request)
- the sample sizes in `results_table.md` add up to the rows actually analysed;
- every p value has a matching effect size and interval;
- `p_value_holm >= p_value` for every comparison;
- unit/scale statements match the dictionary.

### Step 6 - Final self-check
- `result.json` has `case_id`, `status`, `artifacts`, `descriptives`, `tests`, `interpretation`, `evidence`, `uncertainty`, `change_records`;
- no credentials in any file; text files only;
- `analysis_data.csv` reproduces the statistics if the script is rerun.

## Output shape

`/app/output/result.json`:
```json
{
  "case_id": "...",
  "status": "completed | partial | failed",
  "summary": "...",
  "artifacts": [{"path": "analysis_data.csv", "kind": "cleaned_table", "description": "..."}],
  "descriptives": {"<column>": {"n": 0, "mean": 0, "sd": 0, "ci95_mean": [0, 0], "by_group": {}}},
  "tests": [{"test": "welch_t", "p_value": 0.0, "p_value_holm": 0.0, "cohens_d_hedges": 0.0,
             "ci95_diff": [0, 0], "choice_reason": "...", "normality": {}}],
  "interpretation": ["..."],
  "analysis_plan": {},
  "data_quality": {"rows": 0, "missing_by_column": {}, "duplicate_rows_exact": 0},
  "evidence": {"recompute": "python3 scripts/stats_analysis.py ...", "self_checks": {"ok": true}},
  "uncertainty": "...", "limitations": "...", "change_records": [],
  "contract_fields": {"<declared field>": "..."}
}
```

## Failure handling

| Situation | Action |
|---|---|
| No tabular data found | Keep the honest `failed` result, list the discovered files in evidence, explain what was expected. |
| SQLite has several tables | Engine analyses the largest / the plan's `table`; report all table names and row counts in `data_quality`. |
| Group has n<2 | That group is dropped from inference with a note; descriptive stats still reported. |
| Zero variance / constant column | Test returns nothing; record `insufficient_variation` and explain. |
| Non-normal and small n | Rank-based test is chosen automatically; do not force the parametric test. |
| Unknown units | Report the raw scale used and flag unit uncertainty in `uncertainty`. |
| Script crash | Read the traceback, fix the plan/input assumption, or deliver `status: "partial"` with the error. |

## Files

- `scripts/stats_analysis.py` - analysis orchestrator (stdlib only; `--self-test`).
- `scripts/stats_core.py` - distribution functions, effect sizes, correction.
- `scripts/case_probe.py`, `scripts/verify_contract.py` - shared probe/contract tools.
- `config/analysis_plan.json` - explicit plan template.
- `examples/minimal_example.md` - synthetic worked example (marked synthetic).
