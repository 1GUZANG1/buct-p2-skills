# SUBMISSION - 统计分析与结果解读（Research Statistics and Interpretation）

## 好任务

科研人员拿到的往往不是干净表，而是一句很具体的问题："这两组有没有差异、差多少、这个结论有多确定、能不能写进报告。"真实痛点不在算不出数字，而在数字之外：缺失值被当成 0 或整行删掉却不说明、异常值直接进均值、重复记录让样本量虚增、三组数据被塞进两样本 t 检验、从不检验正态性和方差齐性、只报 p 值不报效应量和置信区间、多重比较不校正、报告里 p=0.04 被写成"证明有效"。这类误用会直接污染科研结论，而且极难复核。

本题作品把"描述统计 → 推断统计 → 效应量 → 置信区间 → 结果解释"做成一条可复跑、可核对的流水线，每个检验都记录选择理由与前提筛查结果。

## 好作品

入口 `SKILL.md`，全部纯文本，只依赖 Python 3 标准库（不依赖 scipy/numpy，换环境也能复现）：

- `scripts/stats_core.py`：自实现分布函数（t/F/χ² 的 CDF 与分位数、正态分位数）、Welch t、单因素 ANOVA、Kruskal-Wallis、Mann-Whitney U（含结校正）、Pearson/Spearman（含 Fisher-z 区间）、OLS 斜率与 95% 区间、Holm 多重校正、偏度峰度正态性筛查、IQR 异常值。
- `scripts/stats_analysis.py`：数据接入（CSV/TSV/JSON/SQLite，含编码与分隔符探测）、分析计划（显式 `config/analysis_plan.json` 或按列画像推断）、描述统计（总体 + 分组、含 95% 均值区间）、推断、效应量、解释文本、产物落盘与自检。自检会重新读回 `analysis_data.csv` 核对行数与数字来源。
- `scripts/case_probe.py` / `scripts/verify_contract.py`：先盘点输入与契约，最后校验 `case_id` 和 `output_contract` 全字段。

关键设计：

1. **方法选择有据可查**：每个比较都输出 `normality` 筛查与 `choice_reason`；正态+样本足够才用参数方法，否则自动降为秩方法，绝不硬套。
2. **效应量绑定 p 值**：每个比较同时给 Cohen's d（Hedges 校正）/η²/ε²/秩双列相关，以及 95% 区间。
3. **多重比较校正**：统一 Holm 校正，同时保留原始 p 与校正 p。
4. **不隐去数据问题**：缺失、重复、异常只报告并说明规则，默认不删行（真实数据集如 Iris 本身含合法并列行）。
5. **可复算**：`analysis_data.csv` + 脚本 + 计划 = 同一组数字；`result.json` 里带 recompute 命令。

## 好效果

用随包合成数据（3 组 × 20 行、两组特征分离明显）自测：

- 自动识别分组列与数值列，输出 3 个比较（2 个 ANOVA + 1 个相关）；
- ANOVA 的 F、df、p、η²、ω² 全部落盘，p 值经独立数值方法交叉验证（t 分位数 2.228@df=10、χ² 0.95@df=1 与教科书值一致）；
- 每个比较带 `choice_reason` 与 Holm 校正 p；
- `result.json` 映射出 `descriptive_stats` / `inference_results` / `effect_sizes` / `interpretation` 四个声明的契约字段。

限制（如实）：自测为合成数据，不是平台隐藏案例；正态性筛查在无 scipy 时用偏度/峰度近似而非 Shapiro-Wilk；默认假设样本独立，配对/重复测量设计需在 plan 中声明；分类变量只做描述性关联，不做列联表推断；单位不明确时保留原始量纲并标注不确定性。
