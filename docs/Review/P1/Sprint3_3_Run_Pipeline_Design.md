# Sprint3.3 Run Pipeline Design

本文设计 P1 阶段 Run Pipeline。当前阶段只做设计，不修改代码，不实现训练接口。

当前已完成链路：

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
        ↓
ExperimentRunResult
```

Sprint3.3 的目标是增加 Run 编排层，把前端确认后的实验计划转化为一次可追踪、可查询、可失败恢复的实验运行。

## 1. Run 层职责边界

### Run 负责

Run 是实验执行编排层，位于 Agent Plan / Workflow 与 AutoML Engine 之间。

Run 负责：

- 创建实验运行
- 接收 `confirmedPlan`
- 调用 `PlanValidator`
- 调用 `PlanCompiler`
- 保存 `experiment.yaml`
- 调度 AutoML Engine
- 保存运行状态
- 保存运行日志
- 保存 `ExperimentRunResult`
- 向前端返回运行状态和最终结果

Run 层可以理解为：

```text
用户点击 Run
  ↓
创建 ExperimentRun
  ↓
准备 executable config
  ↓
调用 Engine
  ↓
记录状态与结果
```

### Run 不负责

Run 不做任何实验智能决策。

Run 不负责：

- Dataset 分析
- task type 判断
- metric 推荐
- validation 推荐
- 模型推荐
- Planner reason 解释
- LLM 调用
- 模型训练细节
- Grid Search 细节
- 直接修改 `ExperimentPlan`

边界原则：

```text
Run 编排执行，不做 Planner 决策，不做 Engine 训练逻辑。
```

## 2. Run 输入输出

### 输入

Sprint3.3 的 Run 输入来自前端 Workflow 中的 `confirmedPlan`。

前端当前 `ConfirmedPlan` 包含：

```ts
type ConfirmedPlan = {
  plan_id: string;
  experiment_name: string;
  planner_source: string;
  task_type: string;
  metric: string;
  validation_strategy: string;
  candidate_models: string[];
  dataset_id: string;
  target_column: string;
  group_column: string | null;
  trial_budget: "quick" | "standard" | "deep";
};
```

注意：`confirmedPlan` 是用户确认后的 UI 状态，不应该直接传给 Engine。

### 执行流程

Run Pipeline 的完整流程：

```text
confirmedPlan
        ↓
恢复或构造 ExperimentPlan
        ↓
PlanValidator
        ↓
ValidationResult
        ↓
PlanCompiler
        ↓
experiment.yaml
        ↓
AutoML Engine
        ↓
ExperimentRunResult
        ↓
RunResult Storage
```

### 输出

Run 最终输出 `ExperimentRunResult`，供 Results 页面使用。

Run 过程输出 `ExperimentRunStatus`，供 Run 页面轮询或订阅。

两类输出需要分开：

| 输出 | 用途 | 消费方 |
| --- | --- | --- |
| `ExperimentRunStatus` | 展示运行过程 | Run 页面 |
| `ExperimentRunResult` | 展示实验结果 | Results 页面 |

## 3. Experiment Lifecycle 设计

P1 后建议将当前 P0 生命周期扩展为更细粒度状态。

### 状态定义

| 状态 | 含义 | 进入条件 |
| --- | --- | --- |
| `Draft` | 用户正在配置实验 | 新建实验或修改 Setup |
| `PlanReady` | Planner 已生成计划，等待用户确认 | Generate Plan 成功 |
| `Confirmed` | 用户已确认计划，但尚未开始运行 | 点击确认计划后 |
| `Running` | Run Pipeline 正在执行 | 创建 ExperimentRun 后 |
| `Completed` | Engine 完成并返回结果 | `ExperimentRunResult.status=completed` |
| `Failed` | Run Pipeline 或 Engine 失败 | validation / compile / engine 任一阶段失败 |

### 状态迁移

```mermaid
stateDiagram-v2
  [*] --> Draft
  Draft --> PlanReady: Generate Plan success
  PlanReady --> Draft: Return to Setup / edit config
  PlanReady --> Confirmed: Confirm Plan
  Confirmed --> Running: Start Run
  Running --> Completed: Engine completed
  Running --> Failed: Validation / Compile / Engine failed
  Failed --> Draft: Start new experiment
  Completed --> Draft: Start new experiment
```

### 与 P0 生命周期兼容

当前前端类型为：

```ts
type ExperimentLifecycle = "Draft" | "Running" | "Finished";
```

Sprint3.3 后建议升级为：

```ts
type ExperimentLifecycle =
  | "Draft"
  | "PlanReady"
  | "Confirmed"
  | "Running"
  | "Completed"
  | "Failed";
```

如果需要兼容 P0 页面逻辑，可临时映射：

| P1 状态 | P0 兼容状态 |
| --- | --- |
| `Draft` | `Draft` |
| `PlanReady` | `Draft` |
| `Confirmed` | `Draft` |
| `Running` | `Running` |
| `Completed` | `Finished` |
| `Failed` | `Finished` |

## 4. Run 状态模型

Run 页面需要展示过程态，而不是只展示最终结果。

建议结构：

```ts
type ExperimentRunStatus = {
  experiment_id: string;
  status: "queued" | "preparing" | "running" | "completed" | "failed";
  progress: number;
  current_stage:
    | "validating_plan"
    | "compiling_plan"
    | "loading_dataset"
    | "training"
    | "evaluating"
    | "saving_results"
    | "completed"
    | "failed";
  current_model: string | null;
  current_trial: number | null;
  total_trials: number | null;
  completed_models: string[];
  failed_models: string[];
  logs: string[];
  result_available: boolean;
  error: string | null;
};
```

### 字段说明

| 字段 | 说明 |
| --- | --- |
| `status` | Run 总状态 |
| `progress` | 0-100 的运行进度 |
| `current_stage` | 当前执行阶段 |
| `current_model` | 当前训练模型 |
| `current_trial` | 当前 Grid Search trial |
| `total_trials` | 本次运行总 trial 数 |
| `completed_models` | 已完成模型 |
| `failed_models` | 失败但被隔离的模型 |
| `logs` | 可展示的近期日志 |
| `result_available` | Results 页面是否可以读取结果 |
| `error` | Run 失败原因 |

### 状态更新时机

```text
create_run
  -> status=queued, progress=0

validate_plan
  -> status=preparing, current_stage=validating_plan

compile_plan
  -> status=preparing, current_stage=compiling_plan

engine_start
  -> status=running, current_stage=loading_dataset

model_start
  -> current_stage=training, current_model=<model_id>

trial_complete
  -> current_trial++, progress updated

model_complete
  -> completed_models append

model_failed
  -> failed_models append

engine_complete
  -> status=completed, progress=100, result_available=true

run_failed
  -> status=failed, error=<message>
```

## 5. 前端 Run 页面需要的数据接口

Sprint3.3 建议先设计接口，再实现前后端接入。

### Start Run

```text
POST /api/experiments/run
```

请求：

```json
{
  "confirmed_plan": {
    "plan_id": "plan-001",
    "experiment_name": "sleep_feature_20260712",
    "task_type": "classification",
    "metric": "macro_f1",
    "validation_strategy": "stratified_k_fold",
    "candidate_models": ["logistic_regression", "random_forest"],
    "dataset_id": "dataset-001",
    "target_column": "label",
    "group_column": null,
    "trial_budget": "quick"
  }
}
```

响应：

```json
{
  "experiment_id": "exp-20260712-001",
  "status": "queued",
  "progress": 0,
  "current_stage": "validating_plan",
  "current_model": null,
  "current_trial": null,
  "total_trials": null,
  "completed_models": [],
  "failed_models": [],
  "logs": ["Experiment run created."],
  "result_available": false,
  "error": null
}
```

### Get Run Status

```text
GET /api/experiments/{experiment_id}/status
```

响应：

```json
{
  "experiment_id": "exp-20260712-001",
  "status": "running",
  "progress": 48,
  "current_stage": "training",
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

### Get Run Result

```text
GET /api/experiments/{experiment_id}/result
```

响应：

```json
{
  "status": "completed",
  "experiment_id": "exp-20260712-001",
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

### Run 页面展示建议

Run 页面读取 `ExperimentRunStatus`，展示：

- 总状态
- 总进度
- 当前阶段
- 当前模型
- 当前 trial
- 已完成模型
- 失败模型
- 最近日志
- 完成后进入 Results 的入口

Run 页面不直接读取 `experiment.yaml`，也不解释 Planner reason。

## 6. 后续异步任务扩展方案

Sprint3.3 可以先同步实现，但接口设计应兼容异步。

### 同步 MVP

适合第一版真实接入：

```text
POST /run
  -> validate
  -> compile
  -> run_engine
  -> save_result
  -> return completed status
```

优点：

- 实现简单
- 易于测试
- 不引入任务队列

限制：

- 长任务会阻塞请求
- 浏览器刷新后状态恢复能力弱
- 不适合大数据训练

### 进程内后台任务

第二阶段可升级为 FastAPI `BackgroundTasks`：

```text
POST /run
  -> create run record
  -> enqueue background task
  -> return queued

GET /status
  -> read run state

GET /result
  -> read saved result
```

适合 P1 中期，但仍然不适合多 worker 部署。

### 外部任务队列

后续可升级：

- Celery
- RQ
- Dramatiq
- Arq

状态存储：

- SQLite / PostgreSQL: run metadata
- filesystem / object storage: artifacts
- Redis: transient progress

### Run Storage 设计

建议目录：

```text
workspace/experiments/<experiment_id>/
  configs/
    experiment_plan.json
    validation_result.json
    experiment.yaml
  results/
    experiment_run_result.json
    model_ranking.csv
    metrics.json
  logs/
    train.log
```

Run 层负责写入：

- `experiment_plan.json`
- `validation_result.json`
- `experiment.yaml`
- `experiment_run_result.json`
- `train.log`

Engine 可以返回结果对象，artifact 持久化由 Run 层统一管理，避免 Engine 和 API 层耦合。

## 7. Sprint3.3 建议实现边界

Sprint3.3 实现时建议只做：

- `RunService`
- `ExperimentRunStatus`
- `POST /api/experiments/run`
- `GET /api/experiments/{experiment_id}/status`
- `GET /api/experiments/{experiment_id}/result`
- 同步调用 Engine
- 保存最小 run record

暂不做：

- 任务队列
- WebSocket / SSE
- 多用户并发
- 实验历史管理
- 草稿保存
- artifact 下载
- 报告生成

验收标准：

```text
用户确认 Agent Plan
  ↓
点击 Run
  ↓
后端生成 experiment.yaml
  ↓
AutoML Engine 真实训练
  ↓
Run 页面能看到状态
  ↓
Results 页面能读取 ExperimentRunResult
```
