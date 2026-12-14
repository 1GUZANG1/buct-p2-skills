# research-statistics-and-interpretation

一个面向科研数据的统计分析与结果解读 Agent Skill：从原始表到可复核的统计结论与解释。

## 适用

- 描述统计（样本量、中心位置、离散度、分位数、分布形态、分组汇总）
- 推断统计（两/多组差异、相关、回归斜率），前提筛查与方法选择
- 效应量、95% 置信区间、Holm 多重比较校正
- 把统计结论翻译成科研可判断的表述（统计显著 vs 实际意义）

不适用：实验设计、样本量估算、论文写作、机器学习建模。

## 依赖

- Python 3.8+，仅标准库；SQLite 用内置 `sqlite3`。
- 可选：若运行环境有 scipy，可自行替换正态性检验；本 Skill 不依赖它。

## 快速开始

```bash
python3 scripts/case_probe.py --case /input/case.json --input-dir /input
python3 scripts/stats_analysis.py --case /input/case.json --out /app/output --plan config/analysis_plan.json
python3 scripts/verify_contract.py --case /input/case.json --result /app/output/result.json
```

自测（不需要平台案例）：

```bash
python3 scripts/stats_analysis.py --self-test
```

## 产物

| 文件 | 内容 |
|---|---|
| `analysis_data.csv` | 实际参与分析的表格（逐行可复算） |
| `stats_results.json` | 计划、数据质量、描述统计、所有检验与效果量 |
| `results_table.md` | 人读结果表 + 解释文本 |
| `result.json` | 契约输出（case_id + output_contract 字段 + 证据/不确定性/变更记录） |

## 方法规则

- 两组：正态筛查通过且 n≥20 → Welch t；否则 Mann-Whitney U。
- 多组：正态筛查通过且 n≥20 → 单因素 ANOVA；否则 Kruskal-Wallis。
- 连续×连续：Pearson r（含 Fisher-z 95% 区间）+ Spearman ρ。
- 指定 target：OLS 斜率 + 95% 区间。
- 全部比较做 Holm 校正；同时输出原始 p 与校正 p。

## 限制

- 默认独立样本；配对/重复测量需在 `config/analysis_plan.json` 声明（当前版本给出提示与描述统计，不自动跑配对检验）。
- 无 scipy 时正态性用偏度/峰度筛查，替代 Shapiro-Wilk。
- 不做分类变量列联表推断（仅描述性汇总）。
