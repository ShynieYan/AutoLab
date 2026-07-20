# Sprint3.3-A Run Backend Service Verification Report

## 1. 验证范围

本报告验证 Sprint3.3-A Run Backend Service Implementation。

目标链路：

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

本轮不验证：

- 前端 Run 页面
- API 接口
- WebSocket
- Celery
- Redis
- 外部任务队列
- Workflow lifecycle

## 2. 已实现内容

新增后端 Run 模块：

| 文件 | 作用 |
| --- | --- |
| `backend/app/run/schemas.py` | 定义 `ConfirmedPlan`、`RunStatus`、`RunRecord` |
| `backend/app/run/store.py` | 定义内存级 `InMemoryRunStore` |
| `backend/app/run/service.py` | 实现 `start_run()` 编排逻辑 |
| `backend/app/run/__init__.py` | 暴露 Run Service 公共入口 |

Run 状态支持：

- `QUEUED`
- `RUNNING`
- `COMPLETED`
- `FAILED`

## 3. 完整链路检查

### 3.1 是否调用 PlanValidator

结果：PASS

证据：

`backend/app/run/service.py` 中 `start_run()` 调用：

```python
validation = validate_plan(plan)
```

当 validation 不通过时：

- 返回 `ExperimentRunResult(status="failed")`
- 不生成 `experiment.yaml`
- 不调用 Engine

验证失败用例结果：

```text
FAILED_STATUS failed
FAILED_RECORD_STATUS FAILED
FAILED_YAML_PATH None
FAILED_LOGS [
  'Plan validation failed.',
  'target_missing: Target column is required.',
  'features_empty: At least one feature column is required.'
]
```

### 3.2 是否调用 PlanCompiler

结果：PASS

证据：

`backend/app/run/service.py` 中 validation 通过后调用：

```python
config = compile_plan(plan, validation)
```

随后调用：

```python
render_experiment_yaml(config)
```

并写入：

```text
<run_dir>/configs/experiment.yaml
```

### 3.3 是否调用 AutoML Engine

结果：PASS

证据：

`backend/app/run/service.py` 中生成 YAML 后调用：

```python
result = run_experiment(str(experiment_yaml_path))
```

成功路径验证结果：

```text
SUCCESS_STATUS completed
SUCCESS_BEST_MODEL random_forest
SUCCESS_RECORD_STATUS COMPLETED
SUCCESS_YAML_EXISTS True
```

说明：该结果来自真实 AutoML Engine 执行，不是 mock。

## 4. 是否存在 mock result

结果：PASS

检查：

```text
rg "mock|return .*ExperimentRunResult" backend/app/run -S
```

结论：

- 成功路径没有 mock result
- 成功路径实际调用 `run_experiment()`
- `_failed_result()` 仅用于 validation failed 或 exception failed 的失败返回，不用于伪造成功结果

## 5. 模块依赖边界检查

### 5.1 Run 允许依赖

结果：PASS

`backend/app/run/service.py` 依赖：

- `app.planner.plan_validator.validate_plan`
- `app.planner.plan_compiler.compile_plan`
- `app.planner.plan_compiler.render_experiment_yaml`
- `app.automl.engine.run_experiment`

符合设计：

```text
run
  ↓
planner.validator

run
  ↓
planner.compiler

run
  ↓
automl.engine
```

### 5.2 是否存在反向依赖

结果：PASS

检查：

```text
rg "app\.run|from app\.run|import app\.run" backend/app/automl backend/app/planner backend/app/dataset frontend/src -S
```

结论：

- `automl` 没有依赖 `run`
- `planner` 没有依赖 `run`
- `dataset` 没有依赖 `run`
- `frontend` 没有依赖后端 `run`

没有形成循环依赖。

## 6. Store 范围检查

结果：PASS

当前 store 为：

```python
class InMemoryRunStore:
    ...
    self._records: dict[str, RunRecord] = {}
```

检查结论：

- 没有数据库
- 没有 SQLAlchemy
- 没有 Redis
- 没有 Celery
- 没有 BackgroundTasks
- 没有实验历史列表能力
- 没有用户实验仓库能力

说明：

Run Service 会写入 `experiment.yaml` 到 run workspace，这是为了满足 Engine 只读取 `experiment.yaml` 的架构原则，不等同于数据库持久化或实验历史系统。

## 7. Workflow 影响检查

结果：PASS

检查：

```text
rg "APIRouter|@router|FastAPI|workflowStore|frontend|WebSocket|Celery|Redis" backend/app/run -S
```

结论：

- 没有修改前端 Workflow
- 没有修改 workflow lifecycle
- 没有修改 `confirmedPlan`
- Run 状态与 Workflow 状态分离

当前 Run 状态：

```text
QUEUED / RUNNING / COMPLETED / FAILED
```

当前 Workflow 状态不受影响。

## 8. 测试结果

### 8.1 语法检查

命令：

```text
python -m compileall backend/app/run backend/app/automl
```

结果：PASS

### 8.2 成功路径测试

输入：

- 完整 `ExperimentPlan`
- classification CSV
- `random_forest`
- `stratified_k_fold`
- `macro_f1`

结果：

```text
SUCCESS_STATUS completed
SUCCESS_BEST_MODEL random_forest
SUCCESS_RECORD_STATUS COMPLETED
SUCCESS_YAML_EXISTS True
```

### 8.3 Validation 失败路径测试

输入：

- `target_column=""`
- `feature_columns=[]`

结果：

```text
FAILED_STATUS failed
FAILED_RECORD_STATUS FAILED
FAILED_YAML_PATH None
```

说明：

- validation failed 时没有生成 `experiment.yaml`
- 没有调用 Engine
- 返回 failed result

## 9. 验收结论

Sprint3.3-A Run Backend Service Verification 结果：

```text
PASS
```

当前能力已满足：

```text
confirmedPlan
        ↓
Run Service
        ↓
AutoML Engine
        ↓
ExperimentRunResult
```

建议下一步：

进入 Sprint3.3-B Run API Design / Implementation 前，先确认 API 输入是否继续使用完整 `ExperimentPlan` 快照，还是在后端通过 `plan_id` 从计划存储中恢复完整计划。
