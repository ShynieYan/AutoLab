# Sprint3.3-B Run API Design

本文设计 Sprint3.3-B Run API。当前阶段只新增设计文档，不修改代码，不实现 API。

当前已完成：

```text
confirmedPlan
        ↓
Run Service
        ↓
PlanValidator
        ↓
PlanCompiler
        ↓
experiment.yaml
        ↓
AutoML Engine
        ↓
ExperimentRunResult
```

Sprint3.3-B 的目标是冻结 Run API 契约，为后续 Run API Implementation 和 Run 页面真实化提供稳定边界。

## 1. API 输入策略

### MVP 采用完整 ExperimentPlan 快照

Sprint3.3-B MVP 采用：

```text
Frontend
  ↓
POST /api/run/start
  body: { experiment_plan: {...} }
  ↓
Run Service
```

请求体直接提交完整 `ExperimentPlan` 快照。

示例：

```json
{
  "experiment_plan": {
    "schema_version": "0.1",
    "planner_source": "rule_based",
    "experiment_name": "sleep_feature_20260712",
    "dataset_id": "dataset-001",
    "filename": "sleep_feature.csv",
    "rows": 240,
    "columns": 8,
    "trial_budget": "quick",
    "target_column": "sleep_stage",
    "feature_columns": ["age", "mean_ppg", "std_ppg"],
    "group_column": "subject_id",
    "task": {
      "task_type": "classification",
      "subtype": "multiclass",
      "reasons": []
    },
    "metric": {
      "primary": "macro_f1",
      "reasons": []
    },
    "validation": {
      "strategy": "stratified_k_fold",
      "group_column": null,
      "folds": 5,
      "reasons": []
    },
    "models": {
      "included": [
        {
          "id": "logistic_regression",
          "display_name": "Logistic Regression",
          "reasons": []
        },
        {
          "id": "random_forest",
          "display_name": "Random Forest",
          "reasons": []
        }
      ],
      "excluded": []
    },
    "warnings": [],
    "reasons": [],
    "yaml_preview": ""
  }
}
```

### 不采用 plan_id 恢复

Sprint3.3-B 不采用：

```json
{
  "plan_id": "plan-001"
}
```

原因：

- 当前没有数据库
- 当前没有 Plan Repository
- 当前没有实验历史存储
- 当前没有用户账号体系
- `plan_id -> ExperimentPlan` 的恢复机制尚不存在

如果现在引入 `plan_id`，会提前引入存储生命周期、历史实验管理和多用户隔离设计，超出 Sprint3.3-B 范围。

### 前端数据来源约束

虽然 API 输入是完整 `ExperimentPlan`，但前端不应该手写或重新构造 plan。

正确来源：

```text
Dataset
  ↓
RuleBasedPlanner
  ↓
ExperimentPlan
  ↓
Frontend 保存 Planner 返回快照
  ↓
POST /api/run/start
```

禁止：

- 前端临时拼装 `ExperimentPlan`
- 前端根据 UI 字段重新生成 Planner 输出
- 前端绕过 Planner 直接生成模型、metric、validation 决策

原因：

`ExperimentPlan` 是审计边界。Run API 接收到的 plan 应该是 Planner 输出并经用户确认后的快照。

## 2. API 列表

Sprint3.3-B 设计三个接口：

| API | 作用 |
| --- | --- |
| `POST /api/run/start` | 启动一次实验运行 |
| `GET /api/run/{run_id}` | 查询运行状态 |
| `GET /api/run/{run_id}/result` | 获取运行结果 |

MVP 可以同步执行 Engine，但接口形态保留异步扩展空间。

## 3. POST /api/run/start

### 作用

创建一次 Run，调用 Run Service，并返回 Run 状态。

### 请求

```http
POST /api/run/start
Content-Type: application/json
```

```json
{
  "experiment_plan": {
    "...": "ExperimentPlan snapshot"
  }
}
```

### 同步 MVP 响应

Sprint3.3-C Implementation 可以先同步执行。

训练完成后返回：

```json
{
  "run_id": "run-8d124c24e383",
  "experiment_id": "sleep_feature_20260712",
  "status": "completed",
  "progress": 100,
  "current_model": null,
  "current_trial": null,
  "logs": [
    "Run started.",
    "Loaded experiment.yaml",
    "Completed model: random_forest"
  ],
  "result_available": true
}
```

### 未来异步响应

未来接入后台任务后，接口可以保持不变，但响应变为：

```json
{
  "run_id": "run-8d124c24e383",
  "experiment_id": "sleep_feature_20260712",
  "status": "queued",
  "progress": 0,
  "current_model": null,
  "current_trial": null,
  "logs": ["Run queued."],
  "result_available": false
}
```

### 行为要求

API 只调用 Run Service：

```text
request
  ↓
parse ExperimentPlan
  ↓
Run Service start_run()
  ↓
response
```

API 不直接调用：

- `validate_plan()`
- `compile_plan()`
- `run_experiment()`

这些属于 Run Service 内部职责。

## 4. GET /api/run/{run_id}

### 作用

查询 Run 状态。

### 请求

```http
GET /api/run/{run_id}
```

### 响应

```json
{
  "run_id": "run-8d124c24e383",
  "experiment_id": "sleep_feature_20260712",
  "status": "running",
  "progress": 40,
  "current_model": "random_forest",
  "current_trial": 7,
  "total_trials": 18,
  "completed_models": ["logistic_regression"],
  "failed_models": [],
  "logs": [
    "Compiled experiment.yaml.",
    "Started model: random_forest",
    "Completed random_forest trial 7 fold 3."
  ],
  "result_available": false,
  "error": null
}
```

### MVP 说明

由于 Sprint3.3-A Run Service 当前同步执行，Sprint3.3-C 第一版可能只返回：

- `completed`
- `failed`

但响应结构仍保留：

- `progress`
- `current_model`
- `current_trial`
- `total_trials`

为后续后台任务和真实进度更新预留字段。

## 5. GET /api/run/{run_id}/result

### 作用

获取 `ExperimentRunResult`。

### 请求

```http
GET /api/run/{run_id}/result
```

### 成功响应

```json
{
  "status": "completed",
  "experiment_id": "sleep_feature_20260712",
  "best_model": "random_forest",
  "ranking": [
    {
      "rank": 1,
      "model_id": "random_forest",
      "score": 0.842,
      "metric": "macro_f1",
      "best_params": {
        "n_estimators": 100,
        "max_depth": 8
      },
      "fit_time_sec": 12.4
    }
  ],
  "metrics": {},
  "failed_models": [],
  "logs": []
}
```

### 结果未就绪

如果 Run 仍在运行：

HTTP status:

```text
409 Conflict
```

响应：

```json
{
  "error": "result_not_ready",
  "message": "Experiment result is not available yet.",
  "run_id": "run-8d124c24e383",
  "status": "running"
}
```

## 6. API 职责边界

### API 负责

Run API 负责：

- 接收 HTTP request
- 校验 request body 基础结构
- 将 `experiment_plan` 解析为 `ExperimentPlan`
- 调用 Run Service
- 将 Run Service 返回对象转为 HTTP response
- 将领域错误映射为 HTTP status code

### API 不负责

Run API 不负责：

- DatasetAnalyzer
- Planner
- 模型推荐
- metric 推荐
- validation 推荐
- PlanCompiler 细节
- AutoML Engine 训练细节
- Grid Search 细节
- Workflow lifecycle 修改
- 用户历史实验
- 实验列表

边界原则：

```text
API 只做 HTTP adapter。
Run Service 负责编排。
Engine 负责训练。
```

## 7. 错误规范

### 7.1 Request 格式错误

场景：

- 缺少 `experiment_plan`
- `experiment_plan` 不符合 `ExperimentPlan` schema

HTTP status:

```text
422 Unprocessable Entity
```

响应：

```json
{
  "error": "invalid_request",
  "message": "Request body does not match RunStartRequest schema.",
  "details": []
}
```

### 7.2 Validation 失败

场景：

- target 缺失
- features 为空
- models 为空
- validation 非法

HTTP status:

```text
400 Bad Request
```

响应：

```json
{
  "error": "validation_failed",
  "message": "ExperimentPlan validation failed.",
  "details": [
    {
      "code": "target_missing",
      "message": "Target column is required.",
      "path": "target_column"
    }
  ]
}
```

### 7.3 Run 不存在

HTTP status:

```text
404 Not Found
```

响应：

```json
{
  "error": "run_not_found",
  "message": "Run record does not exist.",
  "run_id": "run-missing"
}
```

### 7.4 Engine 失败

场景：

- dataset 文件不存在
- sklearn 训练异常
- experiment.yaml 读取失败

HTTP status:

```text
500 Internal Server Error
```

响应：

```json
{
  "error": "run_failed",
  "message": "AutoML Engine failed during execution.",
  "run_id": "run-8d124c24e383",
  "details": [
    "Dataset file does not exist: ..."
  ]
}
```

### 7.5 Result 未就绪

HTTP status:

```text
409 Conflict
```

响应：

```json
{
  "error": "result_not_ready",
  "message": "Experiment result is not available yet.",
  "run_id": "run-8d124c24e383",
  "status": "running"
}
```

## 8. 为未来异步任务保留扩展空间

Sprint3.3-C 可以同步实现：

```text
POST /api/run/start
  -> start_run()
  -> Engine completes
  -> return completed status
```

未来可以升级为：

```text
POST /api/run/start
  -> create run
  -> enqueue background task
  -> return queued

GET /api/run/{run_id}
  -> polling status

GET /api/run/{run_id}/result
  -> read completed result
```

为此，API 响应从第一版就保留：

- `run_id`
- `status`
- `progress`
- `current_model`
- `current_trial`
- `total_trials`
- `logs`
- `result_available`

但 Sprint3.3-B 不引入：

- WebSocket
- Server-Sent Events
- Celery
- Redis
- database
- external queue

## 9. 与前端 Run 页面关系

后续前端 Run 页面真实化时，建议流程：

```text
AgentPlanPage
  用户点击确认并开始实验
  ↓
POST /api/run/start
  ↓
workflowStore.setRunStatus(response)
  ↓
navigate("run")
```

Run 页面：

```text
GET /api/run/{run_id}
  ↓
展示 status / progress / current_model / current_trial / logs
```

Results 页面：

```text
GET /api/run/{run_id}/result
  ↓
展示 ExperimentRunResult
```

注意：

- Workflow lifecycle 不由 API 直接修改
- 前端可以根据 API response 更新本地 workflow state
- Run API 不接收 UI-only 的精简 confirmedPlan

## 10. Sprint3.3-C 实现建议

下一 Sprint 实现时建议新增：

```text
backend/app/api/routes_run.py
```

建议 schema：

```text
RunStartRequest
RunStatusResponse
RunErrorResponse
```

建议挂载：

```text
/api/run/start
/api/run/{run_id}
/api/run/{run_id}/result
```

Sprint3.3-C 不做：

- 前端页面改造
- WebSocket
- Celery
- Redis
- 数据库
- 实验历史列表
- 用户权限

验收标准：

```text
POST /api/run/start
  输入完整 ExperimentPlan
  返回 run_id 和 completed / failed status

GET /api/run/{run_id}
  返回 Run 状态

GET /api/run/{run_id}/result
  返回 ExperimentRunResult
```
