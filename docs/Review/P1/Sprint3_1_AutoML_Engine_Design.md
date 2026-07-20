# Sprint3.1 AutoML Engine MVP Design

本文设计 P1 阶段 AutoML Engine MVP 架构。当前阶段只做设计，不修改代码，不实现训练。

当前上游链路：

```text
DatasetAnalyzer
        ↓
RuleBasedPlanner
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

## 1. AutoML Engine 职责边界

### Engine 负责

AutoML Engine 是稳定执行层，只读取 `experiment.yaml`，并根据其中的可执行配置完成实验。

Engine 负责：

- 读取 `experiment.yaml`
- 加载数据
- 构建 preprocessing pipeline
- 执行 validation split
- 训练模型
- 执行 Grid Search
- 计算 metric
- 生成模型 ranking
- 保存 predictions
- 保存 logs
- 保存 artifacts
- 输出 `ExperimentRunResult`

### Engine 不负责

Engine 不做任何 Planner 决策。

Engine 不负责：

- 不判断 task type
- 不推荐 metric
- 不推荐 validation strategy
- 不解释 Planner reasons
- 不调用 LLM
- 不修改 `experiment.yaml`
- 不处理 unsupported models
- 不读取 Agent Plan 页面状态
- 不读取 `ExperimentPlan`

核心原则：

```text
AutoML Engine 只能读取 experiment.yaml。
```

## 2. 输入设计：experiment.yaml

`experiment.yaml` 是 AutoML Engine 的唯一输入。

MVP 必需字段：

```yaml
schema_version: "0.1"

experiment:
  name: sleep_feature_quick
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
  size: small
  max_trials: null

output:
  experiment_dir: null
  save_models: true
  save_predictions: true
  save_report_data: true
  save_logs: true
```

### 字段说明

| Block | Engine 使用方式 |
| --- | --- |
| `dataset` | 定位数据、校验规模 |
| `data` | 确定 target、features、group |
| `task` | 选择分类或回归训练路径 |
| `metric` | 决定主指标和排序方向 |
| `validation` | 构造 split |
| `preprocessing` | 构造 sklearn pipeline |
| `models` | 决定训练模型集合 |
| `search_space` | 决定 Grid Search 空间大小 |
| `output` | 决定保存哪些 artifact |

## 3. MVP 支持模型范围

MVP 使用 sklearn 基础模型，优先保证稳定、可解释、可测试。

### 分类模型

| ID | sklearn 实现 | 说明 |
| --- | --- | --- |
| `logistic_regression` | `sklearn.linear_model.LogisticRegression` | 线性分类 baseline |
| `decision_tree` | `sklearn.tree.DecisionTreeClassifier` | 树模型 baseline |
| `random_forest` | `sklearn.ensemble.RandomForestClassifier` | 稳定非线性 baseline |
| `gaussian_nb` | `sklearn.naive_bayes.GaussianNB` | 快速概率 baseline |

### 回归模型

| ID | sklearn 实现 | 说明 |
| --- | --- | --- |
| `ridge` | `sklearn.linear_model.Ridge` | 线性回归 baseline |
| `lasso` | `sklearn.linear_model.Lasso` | 稀疏线性 baseline |
| `decision_tree_regressor` | `sklearn.tree.DecisionTreeRegressor` | 树回归 baseline |
| `random_forest_regressor` | `sklearn.ensemble.RandomForestRegressor` | 稳定非线性回归 baseline |

### MVP 暂不实现

- XGBoost
- LightGBM
- SVM / SVR 真实训练
- AutoGluon
- 神经网络模型
- 自动特征工程

说明：unsupported model 必须在 `PlanCompiler` 阶段过滤，不进入 `experiment.yaml`。Sprint3.1 MVP Engine 不负责判断、跳过或解释 unsupported model。

## 4. 模型支持策略：Planner / Validator / Compiler / Engine 职责

模型支持策略采用四层边界：

```text
Planner
  ↓ 生成候选模型与推荐理由
Validator
  ↓ 校验计划结构与业务合法性
Compiler
  ↓ 过滤为 Engine 可执行模型集合
experiment.yaml
  ↓ 只包含 supported executable models
Engine
  ↓ 直接执行，不处理 unsupported
```

### Planner 职责

Planner 负责从数据特征和用户配置出发，生成候选模型集合。

Planner 可以：

- 推荐当前 Engine 已支持的模型
- 推荐未来可支持但当前 MVP 不执行的模型
- 根据数据量、任务类型、用户偏好给出 `included` / `excluded` / `warnings`
- 解释模型推荐原因

Planner 不保证所有 `included models` 都能被当前 Sprint3.1 Engine 执行。Planner 的输出仍是产品计划层，不是最终执行配置。

### Validator 职责

Validator 负责校验 `ExperimentPlan` 是否具备可编译前提。

Validator 必须检查：

- `target_column` 是否存在
- `feature_columns` 是否为空
- `models.included` 是否为空
- `task_type` 是否支持
- `validation strategy` 是否合法
- group validation 是否缺少 `group_column`
- `group_column` 是否等于 `target_column`

Validator 不负责根据 Sprint3.1 Engine 能力过滤模型。也就是说，只要 `models.included` 非空，Validator 可以通过模型数量检查；模型是否可执行由 Compiler 决定。

### Compiler 职责

Compiler 是 Planner 世界到 Engine 世界的边界。

Compiler 必须维护 Sprint3.1 Engine 的 supported model registry：

```text
classification:
  - logistic_regression
  - decision_tree
  - random_forest
  - gaussian_nb

regression:
  - ridge
  - lasso
  - decision_tree_regressor
  - random_forest_regressor
```

Compiler 负责：

- 只把 supported models 写入 `experiment.yaml`
- 按 task type 过滤模型
- 将 unsupported models 从可执行配置中移除
- 将被过滤模型写入 compiler warning / provenance / compile metadata
- 如果过滤后模型为空，禁止编译并返回明确错误
- 保证 `experiment.yaml.models` 中不存在 Engine 不支持的模型

Compiler 输出原则：

```text
experiment.yaml.models == Engine can execute directly
```

因此，`svm`、`svr`、`xgboost`、`lightgbm` 等模型可以出现在 Planner recommendation 或 warning 中，但不能进入 Sprint3.1 的 `experiment.yaml.models`。

### Engine 职责

Engine 只读取 `experiment.yaml` 并执行其中的模型。

Engine 可以假设：

- `experiment.yaml` 已经通过 Validator
- `experiment.yaml` 已经由 Compiler 过滤
- `models` 中每个 `id` 都是 Sprint3.1 Engine 支持的可执行模型

Engine 不做：

- unsupported model 判断
- unsupported model fallback
- unsupported model warning
- Planner recommendation 解释
- 编译期模型过滤

如果 Engine 读到未知模型，说明上游 Compiler 存在缺陷。Sprint3.1 中建议 Engine 直接失败并记录 internal configuration error，而不是静默跳过。

## 5. Validation 支持

MVP 支持以下 validation strategy：

| Strategy | sklearn split | 适用场景 |
| --- | --- | --- |
| `k_fold` | `KFold` | 回归或一般任务 |
| `stratified_k_fold` | `StratifiedKFold` | 分类任务 |
| `group_k_fold` | `GroupKFold` | 有 group column 且 group 数量较多 |
| `leave_one_group_out` | `LeaveOneGroupOut` | LOSO / subject-level validation |

### validation.py 职责

`validation.py` 应提供：

```python
def build_splitter(config: ExperimentConfig):
    ...

def iter_splits(splitter, X, y, groups=None):
    ...
```

规则：

- `group_k_fold` 和 `leave_one_group_out` 必须提供 group。
- `stratified_k_fold` 必须提供分类 target。
- `n_splits` 为空时使用合理默认值：
  - `k_fold`: 5
  - `stratified_k_fold`: 5
  - `group_k_fold`: 5
  - `leave_one_group_out`: 由 group 数量决定
- split indices 必须保存，保证可复现。

## 6. Search 策略

MVP 只支持 Grid Search。

```yaml
search_space:
  method: grid
  budget: quick | standard
  size: small | medium
```

### quick / small

目标：

- 快速跑通模型对比。
- 参数组合少。
- 用于判断数据是否可建模。

示例：

```yaml
logistic_regression:
  C: [0.1, 1.0, 10.0]

random_forest:
  n_estimators: [50]
  max_depth: [null, 8]
```

### standard / medium

目标：

- 比 quick 更充分。
- 仍保持可控。

示例：

```yaml
random_forest:
  n_estimators: [100, 200]
  max_depth: [null, 8, 16]
  min_samples_leaf: [1, 3]
```

### deep

`deep` 在 MVP 中只保留 placeholder：

- 不执行大规模搜索。
- 如果收到 `deep`，Engine 可以降级为 `standard` 并记录 warning，或直接返回 unsupported。

建议 Sprint3.1：降级到 `standard`，写入 log 和 result warning。

## 7. 输出：ExperimentRunResult

AutoML Engine 输出 `ExperimentRunResult`，供 Run / Results / Report 使用。

建议结构：

```yaml
experiment_run_result:
  experiment_id: exp-20260712-001
  status: completed
  primary_metric: macro_f1
  metric_direction: maximize
  best_model: random_forest
  ranking:
    - rank: 1
      model_id: random_forest
      display_name: Random Forest
      primary_metric_mean: 0.842
      primary_metric_std: 0.031
      best_params:
        n_estimators: 100
        max_depth: null
      fit_time_sec: 12.4
  metrics:
    random_forest:
      folds:
        - fold: 1
          macro_f1: 0.81
        - fold: 2
          macro_f1: 0.86
      mean:
        macro_f1: 0.842
      std:
        macro_f1: 0.031
  predictions:
    path: predictions/random_forest/predictions.csv
  logs:
    - Loaded experiment.yaml
    - Started random_forest grid search
    - Completed random_forest
  artifacts:
    experiment_yaml: configs/experiment.yaml
    split_indices: configs/split_indices.json
    ranking_csv: results/model_ranking.csv
    metrics_json: results/metrics.json
    predictions_dir: predictions/
    models_dir: models/
    logs_dir: logs/
```

### 必须保存的 artifact

MVP 建议保存：

- `configs/experiment.yaml`
- `configs/split_indices.json`
- `results/model_ranking.csv`
- `results/metrics.json`
- `predictions/<model_id>/predictions.csv`
- `logs/train.log`

模型文件保存可以在 Sprint3.1 作为可选项，优先保证 metrics / ranking / predictions 可用。

## 8. 文件结构设计

建议结构：

```text
backend/app/automl/
  __init__.py
  config_schema.py
  engine.py
  runner.py
  evaluator.py
  validation.py
  search_space.py
  model_registry.py
  preprocessing.py
  artifacts.py
```

### engine.py

顶层入口：

```python
def run_experiment(config_path: str) -> ExperimentRunResult:
    ...
```

职责：

- 读取 config。
- 调用 runner。
- 捕获异常。
- 返回 run result。

### runner.py

执行主流程：

```python
def run_config(config: ExperimentConfig) -> ExperimentRunResult:
    ...
```

职责：

- 加载数据。
- 构造 X/y/groups。
- 构造 splitter。
- 遍历模型。
- 遍历参数。
- 收集结果。

### evaluator.py

指标计算：

```python
def evaluate_classification(y_true, y_pred, metric: str) -> dict:
    ...

def evaluate_regression(y_true, y_pred, metric: str) -> dict:
    ...
```

### validation.py

split 构建：

```python
def build_splitter(config: ExperimentConfig):
    ...
```

### search_space.py

参数网格：

```python
def get_search_space(model_id: str, size: str) -> list[dict]:
    ...
```

### model_registry.py

模型注册：

```python
def build_model(model_id: str, params: dict, random_seed: int):
    ...
```

### preprocessing.py

构建 sklearn pipeline：

```python
def build_preprocessor(X, config: ExperimentConfig):
    ...
```

MVP preprocessing：

- 数值列：`SimpleImputer` + optional `StandardScaler`
- 类别列：`SimpleImputer` + `OneHotEncoder`
- 组合：`ColumnTransformer`

## 9. 前端 Run 页面如何接入

当前 Run 页面仍是 mock。Sprint3.1 后建议改为真实运行状态。

### API 建议

```text
POST /api/experiments/run
```

输入：

```json
{
  "experiment_yaml": "... or config_id ..."
}
```

或者更推荐：

```json
{
  "experiment_config_id": "config-xxx"
}
```

输出：

```json
{
  "experiment_id": "exp-001",
  "status": "running",
  "current_stage": "training",
  "current_model": "random_forest",
  "completed_models": ["logistic_regression"],
  "failed_models": [],
  "log_lines": []
}
```

### Run 页面展示

Run 页面应展示：

- 当前 stage
- 当前 model
- 当前 fold
- 当前 parameter set
- completed models
- failed models
- log lines
- progress

### Results 页面接入

Run completed 后：

```text
GET /api/results/{experiment_id}
```

读取 AutoML Engine 保存的 `ExperimentRunResult` / `report_data.json`。

### P1 MVP 同步/异步选择

建议 Sprint3.1 MVP 可先同步执行：

```text
POST /run
  -> 执行
  -> 返回 completed result
```

如果训练时间较长，再升级为后台 job：

```text
POST /run -> queued
GET /status -> running/completed
GET /results -> result
```

## 10. 后续扩展

### AutoGluon

接入方式：

- 作为 Engine 的一个 backend provider。
- 输入仍为 `experiment.yaml`。
- AutoGluon adapter 将 `ExperimentConfig` 转为 AutoGluon 配置。

原则：

- 不让 Planner 直接调用 AutoGluon。
- 不让 Agent Plan 页面直接调用 AutoGluon。

### Optuna

接入方式：

- 扩展 `search_space.method`：

```yaml
search_space:
  method: optuna
  max_trials: 50
```

MVP 先不实现。

### LLM Agent

LLM Agent 只影响 Planner。

允许：

- 生成或改进 `ExperimentPlan`。
- 根据第一轮结果生成第二轮计划。

禁止：

- LLM 直接调用 AutoML Engine。
- LLM 直接生成并执行未验证配置。

未来链路：

```text
LLM Planner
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

### 多轮 Agentic AutoML

Standard / Deep 后续可扩展为：

```text
Round 1 experiment.yaml
  ↓
AutoML Engine
  ↓
Round 1 results
  ↓
Planner reads summary
  ↓
Round 2 ExperimentPlan
  ↓
PlanValidator + PlanCompiler
  ↓
Round 2 experiment.yaml
```

每一轮仍必须经过 Validator 和 Compiler。

## 11. Sprint3.1 MVP 建议范围

建议 Sprint3.1 只做最小真实训练闭环：

- 读取 `experiment.yaml`
- 支持 CSV 数据路径
- 支持 sklearn preprocessing
- 支持 KFold / StratifiedKFold / GroupKFold / LOSO
- 支持 MVP 模型列表
- Engine 只执行 Compiler 写入的 supported models
- 支持 Grid Search small / medium
- 输出 ranking / metrics / predictions / logs

不做：

- AutoGluon
- Optuna
- LLM Agent
- HTML report
- final model package
- Python project export
- 复杂异步任务系统
