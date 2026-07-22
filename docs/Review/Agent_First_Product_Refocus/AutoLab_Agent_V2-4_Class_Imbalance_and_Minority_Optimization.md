# AutoLab Agent V2-4：少数类与类别不平衡专项优化

日期：2026-07-22

## 1. 完成总结

V2-4 已把 V2-3 的少数类风险识别升级为两条真实可执行链路：受控类别权重和基于 OOF 证据的分类阈值调整。两类动作均生成结构化 Plan Delta，写入 Candidate Plan，经 Validator 和 Compiler 后由下一轮 Engine 实际使用。

重采样本阶段只保留 `class_imbalance_strategy_preview` 协议能力，没有修改原始数据，也没有在 Fold 外执行重采样。

## 2. 少数类专项策略

触发前提：

- 目标模板为“少数类优先”；
- 当前最佳模型具有 Evaluation Artifact；
- minority recall 低于 0.70，或相关 Guardrail 违反；
- 动作位于用户授权的 `class_imbalance` 范围内。

确定性优先级：

1. 支持类别权重且尚未启用时，执行 `set_class_weight_policy=balanced`。
2. 类别权重已启用但少数类仍偏低，且模型有 `predict_proba` 或 `decision_function` 时，评估 `tune_decision_threshold`。
3. 不支持类别权重但支持分数输出时，可直接评估 OOF 阈值动作，并明确说明类别权重不受支持。
4. Artifact、正类或 PR 曲线证据不足时不生成阈值动作，显示“证据不足，无法执行少数类专项优化。”
5. 没有真实动作时，不伪造重采样执行；Preview 仅记录建议。

## 3. 类别权重白名单

当前支持 `balanced`：

- Logistic Regression
- SVM / SVC
- Decision Tree Classifier
- Random Forest Classifier

不在白名单的模型由 Validator 拒绝，并显示：“当前模型不支持类别权重自动调整。”

类别权重保存于 `PlanModel.class_weight_policy`，编译为 `ModelBlock.class_weight_policy`，Engine 构造模型时合并到真实构造参数。每个 Trial 结果记录实际策略。

## 4. 阈值调优能力

适用范围：二分类，且模型提供 `predict_proba` 或 `decision_function`，Evaluation Artifact 明确正类并包含 OOF Precision-Recall 曲线。

证据与执行：

- 阈值只从上一轮 OOF/验证预测生成的 PR 曲线选择，不读取或使用测试集。
- 概率模型默认阈值为 0.5，decision-function 模型默认阈值为 0.0。
- 选择 Recall 至少提高 0.05 的候选点，并在其中优先选择 Precision 较高的确定性阈值。
- 新阈值写入 `PlanModel.decision_threshold` 和 `threshold_target_label`。
- 下一轮每个验证 Fold 在分数提取后使用固定阈值生成预测，再计算主指标和 OOF Artifact。
- Engine 日志记录目标类别和真实应用阈值。

不会使用测试集调阈值，也不会猜测无法确定的正类。

## 5. Plan Delta

`MinorityOptimizationDelta` 包含：

- `operation_type`
- `target_model_id`
- `target_class_label`
- `before` / `after`
- `reason` / `evidence_refs`
- `expected_effect`
- `precision_recall_tradeoff`
- `risk_notice`
- `authorization_result`
- `validator_result`
- `compiler_result`

类别权重 Delta 记录从未启用到 `balanced`；阈值 Delta 记录原阈值、新阈值、目标类别、预计 Recall/Precision 变化和主指标待验证状态。

## 6. 晋升与比较

下一轮仍使用 V2-3 多目标 Guardrail：

- 展示 minority recall、worst-class recall、少数类 Precision、Macro F1、主指标和 CV std。
- 少数类优先模板下，minority recall 提升至少 0.05 且主指标下降不超过容差，可保留为少数类友好候选。
- 性能优先模板仍以主指标为核心，少数类提升不能覆盖明显的主指标下降。
- 任何 Required Guardrail violated、evidence_missing 或 unsupported 都不会默认通过。

## 7. Run 页面

新增“少数类优化”卡片，展示：

- 动作及触发原因
- 模型和目标类别
- 调整前/后类别权重或阈值
- Recall 变化
- Precision 变化
- 主指标变化或“待下一轮 OOF 验证”
- 风险说明
- Validator / Compiler 结果和真实生效状态
- 本轮真实 minority/worst-class Recall、少数类 Precision 与 Macro F1

典型风险文案：“少数类 Recall 预计提升，但 Precision 可能下降，需结合下一轮 OOF 结果确认。”

## 8. 安全边界

- 不修改原始数据、原始标签、Target、Group、Metric 或 Validation。
- 类别权重和阈值必须经过授权、Validator、Compiler。
- 阈值只使用 OOF/验证证据，不使用测试集。
- 不让 LLM 创建 Action 或启动 Run。
- 不自动部署。
- 重采样尚未生产化，不存在验证 Fold 污染。

## 9. 当前仍不支持

- 真实过采样、欠采样、SMOTE 等 Fold 内采样管线
- 多分类 one-vs-rest 阈值矩阵
- 联合阈值与类别权重连续优化
- 测试集阈值选择
- 自动特征工程、新模型池、贝叶斯优化
- LLM Agent 自动执行、自动部署和设备实测

## 10. 修改文件

后端：

- `backend/app/agent/class_imbalance.py`
- `backend/app/agent/schemas.py`
- `backend/app/agent/service.py`
- `backend/app/evaluation/classification.py`
- `backend/app/planner/schemas.py`
- `backend/app/planner/plan_validator.py`
- `backend/app/planner/plan_compiler.py`
- `backend/app/automl/config_schema.py`
- `backend/app/automl/runner.py`
- `backend/tests/agent/test_v24_class_imbalance.py`

前端：

- `frontend/src/components/agent/agentPresentation.ts`
- `frontend/src/components/setup/ExperimentSettingsPanel.tsx`
- `frontend/src/components/run/AgentRunWorkspace.tsx`
- `frontend/src/stores/setupSession.ts`
- `frontend/src/types/p0.ts`
- `frontend/tests/agentV24.test.ts`

## 11. 测试结果

- Backend：`pytest tests -q` → **265 passed**（55.04s）
- Backend：`python -m compileall -q app tests` → **通过**
- V2-1～V2-4 专项回归：**20 passed**
- Frontend：`npm test` → **101 passed**
- Frontend：`npm run typecheck` → **通过**
- Frontend：`npm run build` → **通过**（1645 modules transformed）

覆盖真实不平衡数据触发、类别权重 Delta、白名单与拒绝原因、Candidate Plan/Engine 生效、OOF 阈值来源、before/after、Precision/Recall 权衡、Fold 阈值执行、锁定字段及 V2-1～V2-3 回归。

## 12. 浏览器人工验收手册

### 场景 A：类别权重

1. 新建分类自动优化任务，选择“少数类优先”。
2. 在授权范围勾选“少数类与类别不平衡策略”。
3. 上传明显不平衡数据，选择 Logistic Regression、SVM、Decision Tree 或 Random Forest。
4. Baseline minority recall 低于 0.70 后进入下一轮。
5. 确认“少数类优化”卡片显示 `balanced`、目标类别、原因、风险及三项校验状态。
6. 在运行证据中确认下一轮 Trial 的 `class_weight_policy=balanced`。

### 场景 B：阈值调优

1. 让启用类别权重后的候选仍存在低 minority recall，并允许第三轮。
2. 确认阈值动作引用 OOF Precision-Recall 证据。
3. 核对原阈值、新阈值、目标类别、预计 Recall/Precision 变化。
4. 在 Engine 日志中查找 `Applied OOF-derived decision threshold`。
5. 确认下一轮展示真实少数类指标和主指标，而不是只显示预计值。

### 场景 C：Precision 风险

1. 选择一个提升 Recall 但降低 Precision 的阈值候选。
2. 确认页面显示“少数类 Recall 提升，但 Precision 下降”风险说明。
3. 性能优先模板下若主指标明显下降，确认不会错误晋升为性能最佳。

### 场景 D：不支持模型与证据缺失

1. 选择 KNN、Gaussian NB 或 Gradient Boosting，检查类别权重明确显示不支持。
2. 若模型支持分数输出且 OOF 证据完整，可转为阈值评估；否则不生成动作。
3. 删除或制造缺失 Artifact 的候选，确认显示“证据不足，无法执行少数类专项优化。”

### 场景 E：安全边界

1. 对比前后 Candidate Plan，确认 Target、Group、Metric、Validation 不变。
2. 确认无测试集参与阈值选择。
3. 确认没有真实重采样步骤，也没有修改原始数据或标签。
4. 确认 LLM 不能创建专项 Action 或启动 Run。

## 13. 浏览器自动验收说明

当前 Codex 浏览器工具在本线程仍受 localhost URL 安全策略限制，未绕过策略执行自动点击。真实 Engine、OOF Artifact、Plan Delta、前端组件、类型检查和生产构建均已自动验证；请按第 12 节完成前端人工验收。
