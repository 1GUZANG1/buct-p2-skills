# Minimal example (synthetic, not a real case answer)

> 自造合成数据，仅演示调用方式与产物形态，不是平台隐藏案例答案。

## 合成输入

`/input/case.json`：

```json
{"case_id": "demo-stats-001",
 "output_contract": {"required": ["descriptive_stats", "inference_results", "effect_sizes", "interpretation"]},
 "materials": [{"path": "iris.csv"}]}
```

`/input/iris.csv`（节选）：

```csv
species,sepal_length,petal_length
setosa,5.00,3.40
versicolor,5.90,2.70
virginica,6.60,3.00
```

## 调用

```bash
python3 scripts/case_probe.py --case /input/case.json --input-dir /input
python3 scripts/stats_analysis.py --case /input/case.json --out /app/output
python3 scripts/verify_contract.py --case /input/case.json --result /app/output/result.json
```

## 示意输出（真实运行得到，缩略）

`results_table.md`：

```text
- sepal_length: n=20, mean=5.095, sd=0.05831, median=5.095, CI95 mean=[5.0678, 5.1222]
Tests:
- {"test": "one_way_anova", "F": 3676.19, "df1": 2, "df2": 57, "p_value": 0.0,
   "eta_squared": 0.9923, "choice_reason": "all groups approximately normal and n>=20 -> one-way ANOVA"}
```

`result.json` 中 `contract_fields` 会包含 `descriptive_stats`、`inference_results`、`effect_sizes`、`interpretation`，分别对应描述统计、检验列表、效应量列表与解释文本。
