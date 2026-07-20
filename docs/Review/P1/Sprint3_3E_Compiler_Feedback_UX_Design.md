# Sprint3.3-E Compiler Feedback UX Design

本文设计 Planner 推荐模型与 Engine 实际执行模型不一致时的 Compiler Feedback UX。

当前问题：

```text
Planner:
  logistic_regression
  random_forest
  svm

Compiler:
  过滤 svm

Engine:
  logistic_regression
  random_forest
```

技术架构正确，但用户无法理解为什么 Agent Plan 中看到 SVM，而 Run 日志中没有 SVM。

本设计保持既有架构边界：

```text
Planner 负责推荐
Compiler 负责过滤
Engine 负责执行
```

## 1. Compiler 过滤结果数据结构

建议新增 Compiler 输出结构 `CompileFeedback`。

```ts
type CompileFeedback = {
  recommended_models: CompileModelRef[];
  executed_models: CompileModelRef[];
  filtered_models: FilteredModel[];
  validation_adjustments: ValidationAdjustment[];
};

type CompileModelRef = {
  id: string;
  display_name: string;
  source: "planner";
};

type FilteredModel = {
  id: string;
  display_name: string;
  reason_code:
    | "unsupported_by_engine"
    | "unsupported_for_task"
    | "dependency_missing"
    | "resource_guard"
    | "compiler_policy";
  reason: string;
  severity: "info" | "warning" | "error";
  planner_recommended: true;
};

type ValidationAdjustment = {
  field: "validation.strategy" | "validation.group_column";
  original_value: string | null;
  compiled_value: string | null;
  reason_code: "engine_mvp_limitation" | "unsupported_by_engine";
  reason: string;
};
```

### 示例

```json
{
  "recommended_models": [
    {
      "id": "logistic_regression",
      "display_name": "Logistic Regression",
      "source": "planner"
    },
    {
      "id": "random_forest",
      "display_name": "Random Forest",
      "source": "planner"
    },
    {
      "id": "svm",
      "display_name": "SVM",
      "source": "planner"
    }
  ],
  "executed_models": [
    {
      "id": "logistic_regression",
      "display_name": "Logistic Regression",
      "source": "planner"
    },
    {
      "id": "random_forest",
      "display_name": "Random Forest",
      "source": "planner"
    }
  ],
  "filtered_models": [
    {
      "id": "svm",
      "display_name": "SVM",
      "reason_code": "unsupported_by_engine",
      "reason": "SVM was recommended by Planner, but Sprint3 Engine MVP does not support SVM training yet.",
      "severity": "warning",
      "planner_recommended": true
    }
  ],
  "validation_adjustments": [
    {
      "field": "validation.strategy",
      "original_value": "group_k_fold",
      "compiled_value": "stratified_k_fold",
      "reason_code": "engine_mvp_limitation",
      "reason": "The Planner selected Group K-Fold, but the current Engine MVP only supports Stratified K-Fold for classification."
    }
  ]
}
```

## 2. ExperimentPlan / experiment.yaml 保存方式

### ExperimentPlan

`ExperimentPlan` 继续表示 Planner 的推荐结果。

建议保留：

```ts
ExperimentPlan.models.included
```

语义：

```text
recommended_models
```

也就是说，`ExperimentPlan` 中出现 `svm` 是合理的，因为这是 Planner recommendation。

不建议在 Planner 阶段提前删除 unsupported model，否则会混淆 Planner 和 Compiler 的职责。

### PlanCompiler 输出

建议让 `PlanCompiler` 返回组合结构：

```ts
type CompileResult = {
  config: ExperimentConfig;
  feedback: CompileFeedback;
};
```

其中：

- `config` 用于渲染 `experiment.yaml`
- `feedback` 用于 Agent Plan / Run / Results 展示

### experiment.yaml

`experiment.yaml` 仍然必须只包含 Engine 可执行模型。

建议结构：

```yaml
models:
  - id: logistic_regression
    enabled: true
    search_space: small
  - id: random_forest
    enabled: true
    search_space: small

compiler:
  recommended_models:
    - id: logistic_regression
      display_name: Logistic Regression
    - id: random_forest
      display_name: Random Forest
    - id: svm
      display_name: SVM
  executed_models:
    - id: logistic_regression
      display_name: Logistic Regression
    - id: random_forest
      display_name: Random Forest
  filtered_models:
    - id: svm
      display_name: SVM
      reason_code: unsupported_by_engine
      reason: SVM was recommended by Planner, but Sprint3 Engine MVP does not support SVM training yet.
      severity: warning
  validation_adjustments:
    - field: validation.strategy
      original_value: group_k_fold
      compiled_value: stratified_k_fold
      reason_code: engine_mvp_limitation
      reason: Current Engine MVP only supports Stratified K-Fold for classification.
```

### Engine 读取规则

Engine 仍然只读取：

```yaml
models:
```

Engine 不读取、不解释、不处理：

```yaml
compiler:
```

原因：

- `compiler` block 是可解释性 metadata
- Engine 只执行 executable config
- unsupported model 不能进入 `models`

## 3. Agent Plan 页面展示方案

Agent Plan 页面应区分：

- Planner 推荐模型
- 当前 Engine 将执行的模型
- 当前 Engine 暂不执行的模型

### 推荐展示结构

```text
Model Selection

Recommended by Planner
  ✓ Logistic Regression
  ✓ Random Forest
  ! SVM

Execution Preview
  Will run:
    Logistic Regression
    Random Forest

  Filtered by Compiler:
    SVM
    Reason: 当前 Engine MVP 暂不支持 SVM 训练
```

### 模型卡片状态

建议模型卡片增加状态：

| 状态 | 含义 | 示例 |
| --- | --- | --- |
| `recommended_executable` | Planner 推荐且 Engine 可执行 | Logistic Regression |
| `recommended_filtered` | Planner 推荐但 Compiler 会过滤 | SVM |
| `excluded_by_planner` | Planner 本身排除 | LightGBM dependency missing |

### 文案建议

SVM 卡片：

```text
SVM
Planner 推荐
当前 Engine MVP 暂不支持训练，将由 Compiler 过滤，不会进入本次 Run。
```

顶部提示：

```text
本页显示 Planner 推荐方案。实际 Run 前，Compiler 会生成 Engine 可执行配置。
```

### 用户操作

当前 MVP 不建议让用户强行执行 filtered model。

如果用户选择了 SVM：

- 可以保留选择状态
- 但在确认按钮上方显示 warning
- Run 时仍由 Compiler 过滤

未来当 SVM 支持后，状态自动变为 executable。

## 4. Run 页面展示方案

Run 页面应展示执行集合，而不是仅展示 Planner 推荐集合。

### 推荐结构

```text
Run

Executed Models
  ✓ logistic_regression
  ✓ random_forest

Filtered Before Run
  ! svm
    SVM was recommended by Planner, but current Engine MVP does not support SVM training yet.

Logs
  Loaded experiment.yaml
  Compiler filtered model: svm (unsupported_by_engine)
  Started model: logistic_regression
  ...
```

### Run 日志建议

Run Service 或 Compiler 可以将反馈写入 logs：

```text
Compiler filtered model: svm - unsupported_by_engine
Compiler adjusted validation.strategy: group_k_fold -> stratified_k_fold
```

这样用户在 Run 页面可以直接理解为什么日志中没有 SVM。

### Model Status 表

当前 Run 页面可改为三组：

```text
Executed Models
  logistic_regression  Completed
  random_forest        Completed

Filtered Models
  svm                  Filtered

Failed Models
  <training failures>
```

注意区分：

| 类型 | 含义 |
| --- | --- |
| `filtered_models` | Run 前被 Compiler 移除，不是训练失败 |
| `failed_models` | Engine 已尝试训练，但训练失败 |

SVM 在当前场景应是 `filtered_models`，不是 `failed_models`。

## 5. 对未来支持 SVM / XGBoost / LightGBM 的扩展影响

### 增加模型支持时的变化

当未来 Engine 支持 SVM：

1. `ModelRegistry` 增加 `svm`
2. `search_space.py` 增加 SVM 参数网格
3. `PlanCompiler` supported model registry 包含 `svm`
4. `svm` 自动从 `filtered_models` 转入 `executed_models`
5. Agent Plan 和 Run 页面不需要改变结构

### XGBoost / LightGBM

XGBoost / LightGBM 可能涉及 optional dependency。

Compiler 过滤原因可以是：

```text
dependency_missing
```

示例：

```json
{
  "id": "xgboost",
  "display_name": "XGBoost",
  "reason_code": "dependency_missing",
  "reason": "XGBoost is recommended, but the xgboost package is not installed in the runtime.",
  "severity": "warning",
  "planner_recommended": true
}
```

当依赖安装后：

- `dependency_missing` 消失
- XGBoost 进入 `executed_models`

### AutoGluon

AutoGluon 不建议作为普通模型直接混入 `models`。

更合理方式：

```yaml
engine_provider:
  type: sklearn | autogluon
```

但即使未来支持 AutoGluon，Compiler Feedback 结构仍然适用：

- recommended models
- executed models
- filtered models
- adjusted config

## 6. 推荐实现顺序

建议拆成两个小 Sprint：

### Sprint3.3-E1 Backend Compile Feedback

实现：

- `CompileFeedback`
- `CompileResult`
- `compiler` block 写入 `experiment.yaml`
- Run API 返回 `compile_feedback`
- Run logs 增加 Compiler filter / adjustment 信息

验收：

```text
Planner 推荐 svm
Compiler 过滤 svm
Run API 返回 filtered_models: [svm]
Engine 不执行 svm
```

### Sprint3.3-E2 Frontend Feedback UX

实现：

- Agent Plan 显示 executable / filtered 状态
- Run 页面显示 Executed Models / Filtered Models
- Results 页面可选显示 Compiler Summary

验收：

```text
用户能清楚看到：
SVM 是 Planner 推荐的；
SVM 被 Compiler 过滤；
SVM 没有训练不是失败，而是当前 Engine MVP 不支持。
```

## 7. 不做范围

Sprint3.3-E 不做：

- 实现 SVM 训练
- 实现 XGBoost / LightGBM
- 改变 Planner 推荐策略
- 让 Engine 处理 unsupported model
- 把 filtered model 伪装成 failed model

架构原则保持不变：

```text
Planner recommends.
Compiler filters.
Engine executes.
```
