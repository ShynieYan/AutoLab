# Sprint2.4 RuleBasedPlanner Design

本文用于设计 `DatasetSummary -> RuleBasedPlanner -> experiment_plan.yaml -> Agent Plan` 的架构。当前阶段只做设计，不实现 LLM、不实现模型训练、不修改代码。

## 1. Planner 职责边界

### DatasetAnalyzer 负责

DatasetAnalyzer 的职责是从真实上传数据中生成结构化数据摘要，不做实验决策。

已冻结输入给 Planner 的核心产物为 `DatasetSummary`：

- 文件信息：`filename`、`file_size_bytes`
- 数据规模：`rows`、`columns`
- 数据样例：`preview`
- 列级摘要：`column_summaries`
- 候选目标列：`target_candidates`
- 候选分组列：`group_candidates`

DatasetAnalyzer 可以做：

- CSV / XLSX 读取。
- 行数、列数统计。
- 前 N 行 preview。
- 每列 `dtype`、`missing_count`、`missing_ratio`、`unique_count`。
- 基于列名和数据特征推荐 target candidates。
- 基于列名和 unique 数量推荐 group candidates。

DatasetAnalyzer 不做：

- 不决定最终 target。
- 不决定最终 features。
- 不决定 task type。
- 不推荐 metric。
- 不推荐 validation。
- 不推荐 models。
- 不生成 YAML。
- 不调用 Agent / LLM / AutoML Engine。

### RuleBasedPlanner 负责

RuleBasedPlanner 的职责是根据 `DatasetSummary + 用户实验配置` 生成可解释、可审计、可验证的实验计划。

Planner 负责：

- 校验用户选择的 `target_column`、`feature_columns`、`group_column` 是否存在且合理。
- 根据 target 列摘要判断任务类型：`classification` / `regression`。
- 推荐 primary metric。
- 推荐 validation strategy。
- 推荐候选模型。
- 应用模型过滤和保护机制。
- 生成 `experiment_plan.yaml`。
- 生成 Agent Plan 页面需要展示的摘要、理由、warning。
- 为后续 PlanValidator / PlanCompiler 提供结构化输入。

Planner 不负责：

- 不重新解析原始数据。
- 不执行训练。
- 不计算真实模型指标。
- 不生成最终 `experiment.yaml`。
- 不直接调用 AutoML Engine。
- 不调用 LLM。

## 2. 输入：DatasetSummary 字段

RuleBasedPlanner 的最小输入应包含两部分：

1. `DatasetSummary`
2. 用户确认后的实验配置 `ExperimentDraft`

### DatasetSummary

```yaml
dataset_summary:
  filename: string
  file_size_bytes: integer | null
  rows: integer
  columns: integer
  preview:
    - column_name: value
  column_summaries:
    - name: string
      dtype: string
      missing_count: integer
      missing_ratio: number
      unique_count: integer
      role_hint: string | null
  target_candidates:
    - string
  group_candidates:
    - string
```

### ExperimentDraft

```yaml
draft:
  experiment_name: string
  dataset_id: string
  target_column: string
  feature_mode: all_except_target | manual
  feature_columns:
    - string
  group_column: string | null
  metric: auto | metric_name
  validation_strategy: auto | validation_name
  trial_budget: quick | standard | deep
  selection_mode: agent_auto | manual
  selected_models:
    - string
  max_memory_kb: integer | null
  notes: string | null
```

## 3. 输出：experiment_plan.yaml 设计

`experiment_plan.yaml` 是 Planner 的解释性计划文件，用于 Agent Plan 展示、审计、报告和后续 PlanCompiler 输入。它不是 AutoML Engine 的唯一执行配置；AutoML Engine 后续应读取由 PlanCompiler 生成的 `experiment.yaml`。

建议结构：

```yaml
schema_version: "0.1"
planner:
  source: rule_based
  generated_at: "2026-07-12T00:00:00+08:00"
  fallback_from_llm: false

experiment:
  name: sleep_feature_20260712
  dataset_id: dataset-xxxx
  filename: sleep_feature.csv
  rows: 240
  columns: 8

data:
  target_column: sleep_stage
  feature_mode: all_except_target
  feature_columns:
    - age
    - mean_ppg
    - std_ppg
    - spo2_mean
    - motion_index
  excluded_columns:
    - sleep_stage
    - subject_id
  group_column: subject_id

task:
  type: classification
  subtype: multiclass
  reason:
    - target dtype is string
    - target unique_count is 5

metric:
  primary: macro_f1
  alternatives:
    - balanced_accuracy
    - accuracy
  reason:
    - multiclass classification detected

validation:
  strategy: leave_one_group_out
  group_column: subject_id
  folds: null
  reason:
    - group column is available
    - group count is <= 30

models:
  included:
    - id: logistic_regression
      display_name: Logistic Regression
      task_types: [classification]
      reason: baseline interpretable model
    - id: random_forest
      display_name: Random Forest
      task_types: [classification]
      reason: robust nonlinear baseline
  excluded:
    - id: svm
      reason_code: dataset_too_large
      reason: rows > 10000
      severity: warning

search:
  trial_budget: quick
  search_method: grid
  search_space_size: small

deployment_constraints:
  max_memory_kb: null
  enabled: false

warnings:
  - level: warning
    code: svm_excluded_large_dataset
    message: SVM was excluded because the dataset has more than 10000 rows.

hard_errors: []
```

## 4. 规则设计

### 4.1 任务类型判断

Planner 基于用户确认的 `target_column` 对应的 `ColumnSummary` 判断任务类型。

#### Classification

判断为分类任务的条件：

- `dtype` 为 `string`、`category`、`bool`。
- 或 `dtype` 为 `int`，且 `unique_count` 较低。
- 或 target 列名包含 `label`、`class`、`target`、`outcome`、`stage`、`y`，且 `unique_count` 明显小于 `rows`。

分类子类型：

- `binary_classification`：`unique_count == 2`
- `multiclass_classification`：`unique_count > 2`

#### Regression

判断为回归任务的条件：

- `dtype` 为 `int` 或 `float`。
- `unique_count` 较高。
- `unique_count / rows` 比例较高。
- target 不符合低基数分类特征。

#### 无法判断

如果 target 列不存在、全空、`unique_count < 2`，Planner 应生成 hard error：

```yaml
hard_errors:
  - code: invalid_target
    message: Target column is invalid or has fewer than 2 unique values.
```

### 4.2 Metric 推荐规则

如果用户选择了具体 metric，Planner 应优先保留用户选择，并校验是否支持当前任务类型。

如果用户选择 `auto`：

| 任务类型 | 推荐 primary metric | 备选指标 |
| --- | --- | --- |
| 二分类 | `f1` | `roc_auc`、`balanced_accuracy`、`accuracy` |
| 多分类 | `macro_f1` | `balanced_accuracy`、`accuracy` |
| 类别不平衡分类 | `macro_f1` | `balanced_accuracy` |
| 回归 | `rmse` | `mae`、`r2` |

类别不平衡判断：

- 当前 `DatasetSummary` 还没有类别分布统计，因此 P0.5 可先基于 `target unique_count` 和 `rows` 做弱判断。
- 后续 DatasetAnalyzer 可扩展 `value_counts` 或 `class_distribution`，Planner 再启用严格不平衡判断。

### 4.3 Validation 推荐规则

如果用户选择了具体 validation，Planner 应保留用户选择，并由 PlanValidator 检查是否可执行。

如果用户选择 `auto`：

| 条件 | 推荐策略 |
| --- | --- |
| 有 `group_column` 且 group 数量 `<= 30` | `leave_one_group_out` |
| 有 `group_column` 且 group 数量 `> 30` | `group_k_fold`，`n_splits=5` |
| 无 `group_column` 且分类任务 | `stratified_k_fold`，`n_splits=5` |
| 无 `group_column` 且回归任务 | `k_fold`，`n_splits=5` |
| Quick budget 且数据量较小 | 可降为 `n_splits=3` |
| 数据量不足以做 K-Fold | `holdout`，并生成 warning |

注意：

- `LOSO` 在配置中应统一表达为 `leave_one_group_out`。
- `Group K-Fold` 在配置中应统一表达为 `group_k_fold`。
- 如果存在 group column，不推荐普通随机划分作为默认策略。
- Holdout 只作为快速调试或数据量不足时的降级方案。

## 5. Subject / Group 列处理

Planner 使用用户确认后的 `group_column`，而不是直接使用 `group_candidates`。

处理规则：

1. 如果 `draft.group_column` 不为空：
   - 必须存在于 `column_summaries`。
   - 不能等于 `target_column`。
   - 默认不进入 feature columns。
   - validation 优先推荐 `LOSO` 或 `Group K-Fold`。

2. 如果 `draft.group_column` 为空，但 `DatasetSummary.group_candidates` 非空：
   - Planner 可以在 `experiment_plan.yaml` 中记录候选信息。
   - 不应擅自启用 group validation，除非前端已经自动填入并由用户确认。

3. group 数量计算：
   - 当前 `DatasetSummary` 只有 `unique_count`，Planner 可用 group 列的 `unique_count` 作为 group count。
   - 后续如需每个 group 的样本数分布，应扩展 DatasetAnalyzer。

4. feature 排除：
   - `target_column` 必须排除。
   - `group_column` 默认排除。
   - 常量列、全空列应由 Planner 或 PlanValidator 标记为 excluded / warning。

## 6. 模型过滤机制

### 6.1 Model Registry

RuleBasedPlanner 不应硬编码所有模型细节在规则逻辑里。建议后续维护 `ModelRegistry`：

```yaml
models:
  - id: logistic_regression
    display_name: Logistic Regression
    task_types: [classification]
    dependency: sklearn
    tags: [baseline, interpretable, lightweight]
  - id: random_forest
    display_name: Random Forest
    task_types: [classification, regression]
    dependency: sklearn
    tags: [robust, nonlinear]
```

Planner 只做：

- 读取 registry。
- 按 task type 过滤。
- 按依赖可用性过滤。
- 按数据量保护过滤。
- 按用户手动选择进行白名单锁定。

### 6.2 基础模型推荐

分类模型：

- Logistic Regression
- Random Forest
- XGBoost
- LightGBM
- SVM

回归模型：

- Linear / Ridge Regression
- Random Forest Regressor
- XGBoost Regressor
- LightGBM Regressor
- SVR

### 6.3 依赖缺失过滤

规则：

- `sklearn` 模型作为基础可用模型。
- `xgboost` 未安装时，移除 XGBoost，生成 soft warning。
- `lightgbm` 未安装时，移除 LightGBM，生成 soft warning。
- 如果过滤后没有可执行模型，生成 hard error。

YAML 示例：

```yaml
models:
  excluded:
    - id: lightgbm
      reason_code: dependency_missing
      reason: Python package lightgbm is not installed.
      severity: warning
```

### 6.4 数据量保护

规则：

- `rows > 10000` 时，自动模型选择模式下默认排除 SVM / SVR。
- 如果用户手动选择 SVM / SVR，不阻止执行，但生成 warning。
- 样本量过小且 K-Fold 不可行时，不过滤模型，但 validation 降级并 warning。

SVM 保护 YAML 示例：

```yaml
models:
  excluded:
    - id: svm
      reason_code: dataset_too_large
      reason: SVM excluded because rows > 10000.
      severity: warning
      threshold: 10000
      row_count: 18500
      user_can_override: true
```

### 6.5 用户手动选择模型

如果 `selection_mode == manual`：

- `selected_models` 作为白名单。
- Planner 不新增模型。
- Planner 仍可移除完全不支持当前 task type 的模型。
- 依赖缺失可以 soft warning 并移除。
- SVM 大样本保护不移除用户手动选择的 SVM，只 warning。

## 7. 与未来 LLM Planner 兼容设计

架构原则：Rule-first + LLM-enhanced。

建议统一 Planner 接口：

```text
PlannerInput
  - DatasetSummary
  - ExperimentDraft
  - Settings

PlannerOutput
  - planner_source
  - experiment_plan_yaml
  - planner_summary
  - warnings
  - hard_errors
```

RuleBasedPlanner 和 LLM Planner 都必须输出同一结构。

LLM Planner 兼容要求：

- LLM 只能接收 `DatasetSummary` 和用户配置摘要。
- 不传输完整 `preview` 或原始数据。
- LLM 输出必须经过 schema validation。
- LLM 输出必须经过 PlanValidator。
- LLM 失败时自动降级到 RuleBasedPlanner。
- `experiment_plan.yaml` 必须记录 fallback 信息。

Fallback YAML 示例：

```yaml
planner:
  source: rule_based
  fallback_from_llm: true
  fallback_reason: llm_timeout
```

## 8. 后续 AutoML Engine 输入关系

RuleBasedPlanner 输出的 `experiment_plan.yaml` 不是最终执行配置。

后续链路：

```text
DatasetSummary + ExperimentDraft
        ↓
RuleBasedPlanner
        ↓
experiment_plan.yaml
        ↓
PlanValidator
        ↓
PlanCompiler
        ↓
experiment.yaml
        ↓
AutoML Engine
```

### experiment_plan.yaml

用途：

- Agent Plan 页面展示。
- 审计 Planner 决策。
- 记录模型过滤、warning、fallback。
- 报告生成。
- 实验复盘。

### experiment.yaml

用途：

- AutoML Engine 的唯一执行输入。
- 包含精确可执行配置：
  - dataset path / dataset id
  - target
  - features
  - group
  - validation splits
  - preprocessing
  - models
  - search space
  - metrics
  - outputs

AutoML Engine 不应直接读取 LLM 输出，也不应直接依赖 Agent Plan 页面状态。

## 9. Sprint2.4 建议实现边界

如果后续进入实现，建议 Sprint2.4 只做 RuleBasedPlanner 最小闭环：

- 新增 planner schema。
- 新增 RuleBasedPlanner。
- 从真实 `DatasetSummary` 和 `ExperimentDraft` 生成 `PlannerPreview`。
- 替换当前固定 mock planner 输出。
- 生成可展示的 `yaml_preview`。
- 不实现训练。
- 不实现 LLM。
- 不实现 PlanCompiler。
- 不实现 AutoML Engine。

验收标准：

- 同一份 DatasetSummary 输入能稳定生成同一份 plan。
- classification / regression 能正确判断。
- metric / validation / models 有明确推荐理由。
- group column 会影响 validation 推荐。
- SVM 大样本保护生效。
- 缺失依赖模型不会阻断实验，除非过滤后无模型。
- Agent Plan 页面读取 Planner 输出时不依赖固定 mock。
