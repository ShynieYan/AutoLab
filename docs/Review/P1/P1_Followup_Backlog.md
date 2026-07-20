# P1 Follow-up Backlog

本文记录 P1 阶段运行过程中发现、但不立即打断当前 Sprint 的后续问题。

## P1-FU-001: Agent Plan 显示 SVM，但 Run 不执行 SVM

- 页面：Agent Plan / Run
- 问题描述：Agent Plan 页面会显示 `SVM` 作为推荐模型，但当前 AutoML Engine MVP 不支持 SVM 真实训练。PlanCompiler 会按照已冻结架构过滤 unsupported model，因此 Run 日志中只会看到 `logistic_regression` 和 `random_forest`，不会看到 SVM 调参。
- 当前行为：Planner 推荐 `svm`；Compiler 过滤 `svm`；Engine 只执行 supported models。
- 用户影响：用户会误以为 SVM 应该参与训练，但 Run 页面没有解释它被过滤，容易认为 Run 漏跑模型。
- 架构判断：当前技术行为正确，符合“Compiler 过滤 unsupported，Engine 不处理 unsupported”的边界；问题在于产品提示不完整。
- 建议修改方式：
  - 短期：Agent Plan 或 Run 页面显示“Compiler 已过滤当前 Engine MVP 不支持的模型：SVM”。
  - 中期：在 Run Result / Run Log 中展示 `filtered_models`。
  - 后续：实现 SVM / SVR Engine 支持后，再允许其进入 `experiment.yaml.models` 并参与训练。
- 涉及文件：
  - `frontend/src/pages/AgentPlanPage.tsx`
  - `frontend/src/pages/ExperimentRunPage.tsx`
  - `backend/app/planner/plan_compiler.py`
  - `backend/app/automl/model_registry.py`
- 建议阶段：Sprint3.4 或 Sprint3.2-C
- 是否涉及后端：是，若要输出 `filtered_models` 需要扩展 Compiler / Run API 返回结构。
- 是否影响现有 Run 流程：短期提示不影响；实现 SVM 训练会影响 Engine 模型池和 Grid Search。
- 当前状态：Backlog
