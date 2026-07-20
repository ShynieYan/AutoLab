# P0.5 Final Freeze Report

生成日期：2026-07-12

## 1. P0.5 完成情况

P0.5 已完成从实验配置到真实执行结果展示的最小产品闭环。

已完成能力：

- Workflow Foundation：支持新实验 reset、统一入口、Run 后只读、confirmedPlan 驱动后续页面。
- Dataset Understanding：上传数据后生成 DatasetSummary，并支持数据预览、候选 Target / Group。
- DatasetAnalyzer Backend：CSV / XLSX 真实读取，输出 rows、columns、preview、column summaries、target candidates、group candidates。
- RuleBasedPlanner：基于 DatasetSummary 和 ExperimentDraft 生成 ExperimentPlan。
- PlanValidator：对 ExperimentPlan 做 hard error 校验。
- PlanCompiler：将 ExperimentPlan 编译为 experiment.yaml，并输出 CompileFeedback。
- AutoML Engine MVP：从 experiment.yaml 读取配置并执行 sklearn 真实训练。
- Run Service / Run API：串联 Validator、Compiler、Engine，提供运行结果。
- Run Frontend Integration：前端通过 Run API 启动实验并展示真实状态、日志、Compiler Feedback。
- Results Productization：Results 页面已改为使用真实 ExperimentRunResult，不再依赖旧 mock result summary。
- UI Polish：在不重构页面结构的前提下，补齐 Results、loading、empty、status、table、model detail、compiler feedback 的一致样式。

## 2. 功能闭环说明

当前 P0.5 Freeze 后的主链路：

```text
Upload Dataset
  ↓
DatasetAnalyzer
  ↓
DatasetSummary
  ↓
RuleBasedPlanner
  ↓
ExperimentPlan
  ↓
PlanValidator
  ↓
PlanCompiler
  ↓
experiment.yaml + CompileFeedback
  ↓
AutoML Engine
  ↓
ExperimentRunResult
  ↓
Run / Results UI
```

架构边界保持不变：

- Planner recommends.
- Compiler filters.
- Engine executes.

Results 页面数据来源：

- `GET /api/run/{run_id}/result`
- `workflowStore.result`
- `ExperimentRunResult`

Results 页面不再调用旧 mock Results API。

## 3. 用户完整使用流程

1. 用户点击 `AutoML Lab` 或 `开启新实验`。
2. 系统 reset workflow，并回到 `Start a new experiment`。
3. 用户点击 `Feature Table AutoML`。
4. 用户上传 CSV / XLSX 数据。
5. DatasetAnalyzer 生成 DatasetSummary。
6. 用户确认 Target、Features、Subject / Group、Metric、Validation、Model Preference。
7. 用户点击 `Generate Plan`。
8. RuleBasedPlanner 生成 Agent Plan。
9. 用户确认计划并开始实验。
10. Run API 调用 Run Service。
11. Run Service 调用 Validator、Compiler、AutoML Engine。
12. Engine 执行真实 sklearn 训练。
13. Run 页面展示真实 status、logs、executed models、filtered models。
14. 用户点击查看 Results。
15. Results 页面展示 Experiment Summary、Best Model、Leaderboard、Model Details、Failed Models、Compiler Feedback。

## 4. 已完成 Sprint 列表

- Sprint1.1 Workflow Foundation
- Sprint1.2 Home Entry Consistency
- Sprint2.1 Setup Input Constraint
- Sprint2.2 Dataset Understanding
- Sprint2.3 DatasetAnalyzer Backend
- Sprint2.4-A RuleBasedPlanner
- Sprint2.4-B Agent Plan Integration
- Sprint2.4-C Planner Loading UX Fix
- Sprint2.5-A PlanValidator
- Sprint2.5-B PlanCompiler
- Sprint3.2-A AutoML Engine Core MVP
- Sprint3.2-B AutoML Engine Grid Search Enhancement
- Sprint3.3-A Run Backend Service
- Sprint3.3-B Run API Design
- Sprint3.3-C Run API Implementation
- Sprint3.3-D Run Frontend Integration
- Sprint3.3-E Compiler Feedback UX Design
- Sprint3.3-E1 Backend Compile Feedback
- Sprint3.3-E2 Frontend Compiler Feedback UX
- Sprint4 Results Productization
- Sprint5 UI Polish

## 5. 未完成事项（进入 P1/P2）

P1/P2 后续事项：

- SVM / XGBoost / LightGBM / AutoGluon 支持。
- HTML / PDF 报告导出。
- 实验历史、草稿保存、数据库存储。
- 异步任务队列、WebSocket、真实实时进度。
- 模型 artifact 保存、模型下载、模型部署。
- LLM Planner / Agent 增强。
- Dataset Library 真实仓库。
- Results 页面预测结果、报告页、完整 artifact 浏览。

明确不属于 P0.5 Freeze：

- 数据库
- Redis
- Celery
- WebSocket
- 任务队列
- 更多模型
- 模型部署
- 历史实验管理

## 6. 最终验收 Checklist

Workflow：

- [ ] 点击 `AutoML Lab` 会 reset workflow 并回到首页。
- [ ] 点击 `开启新实验` 会 reset workflow 并回到首页。
- [ ] Run 后 Setup / Agent Plan 保持只读。
- [ ] Run / Results 使用 confirmedPlan，不读取 draft。

Dataset：

- [ ] 上传 CSV 可生成 DatasetSummary。
- [ ] 上传 XLSX 可生成 DatasetSummary。
- [ ] DatasetSummary 包含 rows、columns、preview、column summaries、target candidates、group candidates。

Planner / Compiler：

- [ ] Generate Plan 调用真实 Planner API。
- [ ] Agent Plan 展示 Planner 推荐模型。
- [ ] Compiler Feedback 区分 executed models 和 filtered models。
- [ ] Filtered models 不被标记为 failed models。

Run：

- [ ] 点击确认方案并开始实验后调用 Run API。
- [ ] Run 页面展示真实 run status 和 backend logs。
- [ ] Run 页面展示 executed models、filtered models、failed models。
- [ ] 后端同步执行时不模拟虚假 progress / trial / fold。

Results：

- [ ] Results 页面使用真实 ExperimentRunResult。
- [ ] Results 页面不依赖旧 mock Results API。
- [ ] 展示 Experiment Summary。
- [ ] 展示 Best Model、Best Score、Metric。
- [ ] 展示 Model Ranking Table。
- [ ] 展示 best_params。
- [ ] 展示 fold scores / trials。
- [ ] 展示 Failed Models，并明确是 training failure。
- [ ] 展示 Compiler Feedback，包括 Executed Models、Filtered Models、Filtering Reason。

Build：

- [x] `npm run build` 通过。

## Freeze 建议

建议进入 P0.5 Final Freeze 人工验收。

如果上述 Checklist 在人工验收中全部通过，可以冻结 P0.5，并将后续能力按 P1/P2 Backlog 推进。
