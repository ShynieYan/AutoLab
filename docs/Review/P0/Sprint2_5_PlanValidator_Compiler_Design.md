# Sprint2.5 PlanValidator + PlanCompiler Design

本文设计 `ExperimentPlan -> PlanValidator -> PlanCompiler -> experiment.yaml -> AutoML Engine` 架构。当前阶段只做设计，不修改代码，不实现训练。

## 1. 当前 ExperimentPlan 结构分析

当前 `ExperimentPlan` 位于 `backend/app/planner/schemas.py`，由 `RuleBasedPlanner` 生成，并已接入 Agent Plan 页面。

当前结构：

```yaml
schema_version: "0.1"
planner_source: rule_based
experiment_name: string
dataset_id: string
filename: string
rows: integer
columns: integer
target_column: string
feature_columns:
  - string
group_column: string | null
task:
  task_type: classification | regression
  subtype: string | null
  reasons:
    - code: string
      message: string
metric:
  primary: string
  reasons:
    - code: string
      message: string
validation:
  strategy: string
  group_column: string | null
  folds: integer | null
  reasons:
    - code: string
      message: string
models:
  included:
    - id: string
      display_name: string
      reasons:
        - code: string
          message: string
  excluded:
    - id: string
      display_name: string
      reason_code: string
      reason: string
      severity: info | warning | error
warnings:
  - level: info | warning | error
    code: string
    message: string
reasons:
  - code: string
    message: string
yaml_preview: string
```

定位：

- `ExperimentPlan` 是 Planner 输出。
- 面向 Agent Plan 展示、审计、解释和用户确认。
- 包含推荐结果和理由。
- 当前不包含完整 AutoML Engine 执行参数。

## 2. 为什么 ExperimentPlan 不能直接进入 AutoML Engine

`ExperimentPlan` 不能直接作为 AutoML Engine 输入，原因如下。

### 2.1 它是解释性计划，不是执行配置

`ExperimentPlan` 记录的是 Planner 的判断结果：

- 为什么判断为 classification / regression。
- 为什么推荐某个 metric。
- 为什么推荐某个 validation。
- 为什么选择或排除某些模型。

AutoML Engine 需要的是严格、稳定、可执行配置，例如：

- 数据读取位置。
- target / features / group 的精确列名。
- validation split 参数。
- 模型实现类。
- search space。
- 输出目录。

### 2.2 它允许展示字段和解释字段

例如：

- `display_name`
- `reasons`
- `warnings`
- `yaml_preview`

这些字段对用户有价值，但 AutoML Engine 不应依赖它们执行训练。

### 2.3 它尚未经过执行合法性校验

Planner 可以生成计划，但计划仍可能存在问题：

- target 不存在。
- features 为空。
- metric 与 task 不兼容。
- validation 缺少 group。
- models 被过滤后为空。

这些必须由 `PlanValidator` 统一判定。

### 2.4 它没有完整 search_space

当前 `ExperimentPlan.models.included` 只有模型 ID、显示名和理由。AutoML Engine 还需要：

- 参数网格。
- 搜索轮次。
- trial budget。
- preprocessing。
- random seed。
- 输出路径。

这些应由 `PlanCompiler` 编译进入 `experiment.yaml`。

## 3. PlanValidator 设计

### 3.1 职责

`PlanValidator` 负责判断 `ExperimentPlan` 是否可以进入编译阶段。

职责：

- 校验 `ExperimentPlan` 结构完整性。
- 校验 target / features / group 合法性。
- 校验 task / metric / validation 是否兼容。
- 校验模型列表是否可执行。
- 生成 hard errors 和 warnings。
- 不修改原始 plan。
- 不生成 `experiment.yaml`。
- 不执行训练。

### 3.2 输入

```yaml
input:
  experiment_plan: ExperimentPlan
```

后续可扩展：

```yaml
context:
  model_registry: ModelRegistry
  dataset_registry: DatasetRegistry
  dependency_status:
    sklearn: installed
    xgboost: missing
    lightgbm: missing
```

### 3.3 Hard Error 规则

Hard Error 会阻止进入 PlanCompiler。

| Code | 条件 | 说明 |
| --- | --- | --- |
| `target_missing` | `target_column` 为空或不存在 | 无法训练 |
| `features_empty` | `feature_columns` 为空 | 无可用特征 |
| `models_empty` | `models.included` 为空 | 无可执行模型 |
| `validation_invalid` | validation strategy 不支持或参数不完整 | 无法切分数据 |
| `metric_task_mismatch` | metric 不支持当前 task | 指标不可计算 |
| `group_required_missing` | Group validation 但无 group column | 无法执行 GroupKFold / LOSO |
| `group_equals_target` | group column 等于 target column | 数据语义错误 |
| `unsupported_task_type` | task 不属于 classification/regression | Engine 不支持 |

### 3.4 Warning 规则

Warning 不阻止进入 PlanCompiler，但必须写入结果。

| Code | 条件 | 说明 |
| --- | --- | --- |
| `svm_large_dataset` | rows > 10000 且 SVM/SVR 被选择或排除 | 大样本训练风险 |
| `optional_dependency_missing` | XGBoost / LightGBM 等依赖缺失 | 可移除模型继续执行 |
| `missing_values_detected` | 数据存在缺失值 | 需要 preprocessing |
| `high_missing_ratio` | 某些列缺失率高 | 可能影响训练 |
| `high_cardinality_feature` | 特征唯一值过高 | 可能需要编码或过滤 |
| `group_column_in_features` | group column 出现在 features 中 | 编译阶段应移除 |
| `holdout_with_group` | 有 group 却使用 holdout | 可能存在数据泄漏 |

### 3.5 ValidationResult 结构

建议结构：

```yaml
validation_result:
  status: pass | warning | failed
  hard_errors:
    - level: error
      code: string
      message: string
      path: string | null
  warnings:
    - level: warning
      code: string
      message: string
      path: string | null
  normalized_plan:
    # optional
    # P0.5 可暂不输出；后续可用于记录修正后的 plan
  summary:
    can_compile: boolean
    warning_count: integer
    error_count: integer
```

示例：

```yaml
status: failed
hard_errors:
  - level: error
    code: features_empty
    message: No feature columns are available for training.
    path: data.feature_columns
warnings:
  - level: warning
    code: missing_values_detected
    message: 3 columns contain missing values.
    path: dataset.column_summaries
summary:
  can_compile: false
  warning_count: 1
  error_count: 1
```

## 4. PlanCompiler 设计

### 4.1 职责

`PlanCompiler` 负责把已经通过验证的 `ExperimentPlan` 编译成 AutoML Engine 可执行的 `experiment.yaml`。

职责：

- 读取 `ExperimentPlan`。
- 读取 `ValidationResult`。
- 确认没有 hard errors。
- 生成稳定、可执行、最小必要的 `experiment.yaml`。
- 将展示字段、解释字段、warning 文案与执行配置分离。
- 为 AutoML Engine 提供唯一输入。

PlanCompiler 不负责：

- 不重新推荐 metric / validation / models。
- 不调用 LLM。
- 不训练模型。
- 不修改 DatasetAnalyzer 输出。

### 4.2 输入

```yaml
input:
  experiment_plan: ExperimentPlan
  validation_result: ValidationResult
```

后续可扩展：

```yaml
context:
  dataset_location:
    dataset_id: string
    source_path: string
  output_root: string
  random_seed: integer
  model_registry: ModelRegistry
```

### 4.3 输出：experiment.yaml

`experiment.yaml` 是 AutoML Engine 的唯一执行输入。

建议结构：

```yaml
schema_version: "0.1"

experiment:
  name: sleep_feature_20260712
  dataset_id: dataset-fixed
  random_seed: 42

dataset:
  filename: sleep_feature.csv
  source_path: null
  rows: 240
  columns: 8

data:
  target: sleep_stage
  features:
    - age
    - mean_ppg
    - std_ppg
    - spo2_mean
  group: subject_id

task:
  type: classification
  subtype: multiclass

metric:
  primary: macro_f1
  direction: maximize

validation:
  strategy: leave_one_group_out
  group_column: subject_id
  n_splits: null
  shuffle: false

preprocessing:
  missing_values:
    strategy: auto
  categorical:
    strategy: auto
  scaling:
    strategy: auto

models:
  - id: logistic_regression
    enabled: true
    search_space: small
  - id: random_forest
    enabled: true
    search_space: small

search_space:
  budget: quick
  method: grid
  max_trials: null

output:
  experiment_dir: null
  save_models: true
  save_predictions: true
  save_report_data: true
  save_logs: true

provenance:
  planner_source: rule_based
  experiment_plan_schema_version: "0.1"
  validation_status: pass
```

### 4.4 字段说明

#### dataset

记录数据来源和规模。P0.5 当前可以只有 `dataset_id` 和 `filename`；后续真实训练必须补充可读取路径或 dataset registry 引用。

#### data

AutoML Engine 只使用这里的字段决定训练列：

- `target`
- `features`
- `group`

`group` 可以为 `null`。

#### task

只允许：

- `classification`
- `regression`

#### metric

`direction` 由 metric 决定：

- `f1`、`macro_f1`、`balanced_accuracy`、`accuracy`、`r2`：`maximize`
- `rmse`、`mae`：`minimize`

#### validation

统一内部命名：

- `leave_one_group_out`
- `group_k_fold`
- `stratified_k_fold`
- `k_fold`
- `holdout`

#### models

只保留可执行模型。被排除模型不进入 `models`，但应保存在 `experiment_plan.yaml` 或 report data 中用于审计。

#### search_space

P0.5 可先支持：

- `quick -> small`
- `standard -> medium`
- `deep -> placeholder`

## 5. AutoML Engine 接口设计

### 5.1 原则

AutoML Engine 只能读取 `experiment.yaml`。

禁止：

- 不直接读取 `ExperimentPlan`。
- 不直接读取 LLM 输出。
- 不直接读取 Agent Plan 页面状态。
- 不重新解释 Planner reasons。

### 5.2 Engine 输入

```python
run_experiment(config_path: str) -> ExperimentRunResult
```

或：

```python
run_experiment(config: ExperimentConfig) -> ExperimentRunResult
```

其中 `ExperimentConfig` 必须由 `experiment.yaml` 解析得到。

### 5.3 Engine 输出

建议结构：

```yaml
experiment_run_result:
  experiment_id: string
  status: completed | failed
  primary_metric: string
  best_model: string
  ranking:
    - model: string
      metric: number
      std: number | null
  artifacts:
    experiment_yaml: string
    split_indices: string
    model_dir: string
    report_data: string
  logs:
    - string
```

### 5.4 执行边界

AutoML Engine 负责：

- 加载 `experiment.yaml`。
- 读取数据。
- 执行 split。
- 执行 preprocessing。
- 训练模型。
- 计算指标。
- 保存 artifacts。

AutoML Engine 不负责：

- 不决定 task。
- 不推荐 metric。
- 不推荐 validation。
- 不解释 Planner reason。
- 不调用 LLM。

## 6. 与未来 LLM Planner 兼容

未来 LLM Planner 必须和 RuleBasedPlanner 输出同一种 `ExperimentPlan`。

统一链路：

```text
DatasetSummary + ExperimentDraft
        ↓
RuleBasedPlanner or LLMPlanner
        ↓
ExperimentPlan
        ↓
PlanValidator
        ↓
PlanCompiler
        ↓
experiment.yaml
        ↓
AutoML Engine
```

兼容要求：

- LLM Planner 输出必须符合 `ExperimentPlan` schema。
- LLM Planner 输出必须经过 `PlanValidator`。
- LLM Planner 不能直接生成 `experiment.yaml` 绕过 Validator。
- LLM Planner 不能直接驱动 AutoML Engine。
- 如果 LLM 输出格式错误或验证失败，可降级 RuleBasedPlanner。
- fallback 记录保存在 `ExperimentPlan` 或 `experiment_plan.yaml` provenance 中。

示例：

```yaml
provenance:
  planner_source: rule_based
  fallback_from_llm: true
  fallback_reason: llm_schema_validation_failed
```

## 7. 文件结构建议

建议后续文件结构：

```text
backend/app/planner/
  schemas.py
  rule_based_planner.py
  llm_planner.py
  plan_validator.py
  plan_compiler.py
  model_registry.py

backend/app/automl/
  engine.py
  config_schema.py
  runner.py
  validation.py
  search_space.py
  evaluator.py
  deployment_check.py

backend/app/api/
  routes_planner.py
  routes_experiment.py
```

### plan_validator.py

建议接口：

```python
def validate_plan(plan: ExperimentPlan) -> ValidationResult:
    ...
```

### plan_compiler.py

建议接口：

```python
def compile_plan(plan: ExperimentPlan, validation: ValidationResult) -> ExperimentConfig:
    ...

def render_experiment_yaml(config: ExperimentConfig) -> str:
    ...
```

### config_schema.py

定义 AutoML Engine 可执行配置：

```python
class ExperimentConfig(BaseModel):
    schema_version: str
    experiment: ExperimentBlock
    dataset: DatasetBlock
    data: DataBlock
    task: TaskBlock
    metric: MetricBlock
    validation: ValidationBlock
    preprocessing: PreprocessingBlock
    models: list[ModelBlock]
    search_space: SearchSpaceBlock
    output: OutputBlock
```

## 8. 建议实现顺序

1. 定义 `ValidationResult` schema。
2. 实现 `PlanValidator` hard error。
3. 实现 `PlanValidator` warning。
4. 定义 `ExperimentConfig` schema。
5. 实现 `PlanCompiler`。
6. 生成 `experiment.yaml` preview。
7. 在 Agent Plan 页面显示 validation result。
8. 后续再接入 AutoML Engine。

## 9. 当前阶段边界

Sprint2.5 设计阶段不做：

- 不实现真实训练。
- 不实现 split。
- 不实现模型 registry 完整依赖检测。
- 不实现 LLM Planner。
- 不实现 AutoML Engine。
- 不修改当前 RuleBasedPlanner 核心逻辑。

本阶段目标是明确下一步工程边界：`ExperimentPlan` 必须先通过 `PlanValidator`，再由 `PlanCompiler` 生成 `experiment.yaml`，最后 AutoML Engine 只读取 `experiment.yaml`。
