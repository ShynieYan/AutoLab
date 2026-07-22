# AutoLab Agent V2-2：动态 Trial 分配与跨模型预算调度

日期：2026-07-22

## 1. 完成总结

V2-2 已实现确定性 `allocate_model_trials` 动作。Agent 根据上一轮真实排名、主指标、CV 稳定性、参数空间变化和资源风险，在用户授权的剩余 Trial 内为每个 Candidate Plan 模型写入独立配额。配额经过权限检查、Validator、Compiler，并由 Engine 在模型级网格入口真实执行。

本阶段没有新增模型、LLM 执行能力、贝叶斯优化或训练算法。Target、Group、Metric、Validation 等锁定字段保持不变。

## 2. Trial 分配规则 V1

调度为确定性规则：

- 当前排名第一的模型获得较高权重。
- Top 模型分差小于阈值时，Top 候选采用相对均衡权重。
- 明显落后的模型只保留少量验证预算；失败、不可执行或被资源约束过滤的模型配额为 0。
- CV 波动超过稳定性阈值时限制增配，不用更多 Trial 掩盖稳定性问题。
- 已有模型级参数空间调整的模型增加探索权重。
- Flash/模型大小风险限制高风险领先模型的配额，为较轻候选保留预算。
- 每轮调度目标上限为 30 Trial，同时受 Session 剩余授权预算约束。
- 分配总额超过剩余预算时自动按权重缩减；没有剩余预算时不创建下一轮。

V1 不进行概率采样或连续优化，结果在相同输入下可复现。

## 3. Plan Delta 协议

每个模型产生一个 `TrialAllocationDelta`：

- `operation_type: allocate_model_trials`
- `target_model_id`
- `before_trials` / `after_trials`
- `reason` / `evidence_refs`
- `previous_rank` / `previous_score` / `cv_std`
- `expected_total_trials` / `remaining_budget`
- `available_parameter_combinations`
- `expected_actual_trials` / `quota_limited_by_grid`
- `authorization_result`
- `validator_result`
- `compiler_result`

模型 ID 只来自已确认 Plan 中的模型，不接受自由字符串。每模型配额范围为 0–100，Plan 总配额超过 100 时 Validator 拒绝。

## 4. Engine 真实执行链路

`Evaluation → 确定性调度器 → TrialAllocationDelta → PlanModel.trial_quota → Validator → ModelBlock.trial_quota → Compiler → Engine`

Engine 先生成该模型真实参数组合，再按配额截断：

- `actual_trials = min(trial_quota, available_parameter_combinations)`
- 配额为 0 时跳过模型，并记录跳过原因。
- Engine 结果保存 `allocated_trials`、`available_parameter_combinations`、`actual_trials` 和 `trial_quota_limited_by_grid`。
- Session 预算消耗按实际执行 Trial 计数，不把无法执行的配额记为消耗。
- 启动下一轮前仍通过既有总 Trial 预检，Session 总 Trial 不超过 100 或用户授权上限。

## 5. Run 页面展示

Optimization Round 新增“Trial 分配”卡片，逐模型展示：

- 模型名称
- 上一轮排名、主指标、CV 波动
- 分配前/后配额及增减量
- 分配原因
- 预计本轮分配总数与分配前剩余预算
- Validator / Compiler 状态及是否真实生效

当网格组合少于配额时，页面明确显示：

> 该模型可用参数组合少于分配 Trial，实际执行 Trial 数以可用组合为准。

## 6. 安全边界与停止条件

- 最多 3 轮，包含 Baseline。
- 总 Trial ≤ 100，且不超过用户授权上限。
- 保留最长运行时间、patience、达标、预算不足和无合法动作停止。
- 不修改 Dataset、Target、Group、Feature 语义、Metric、Validation 或原始标签。
- 不绕过 Validator、Compiler 或预算预检。
- LLM 不能创建 Trial 分配 Action，也不能启动 Run。

## 7. 当前仍不支持

- 少数类 Recall 专项优化
- LLM Agent 自动执行
- 贝叶斯优化与连续参数优化
- 自动特征工程或新模型池
- 跨 Session 预算迁移
- 根据实际运行耗时动态重分配正在执行中的 Trial
- 异步任务队列、自动部署、设备实测及生产级 C/C++

## 8. 修改文件

后端：

- `backend/app/agent/schemas.py`
- `backend/app/agent/service.py`
- `backend/app/planner/schemas.py`
- `backend/app/planner/plan_validator.py`
- `backend/app/planner/plan_compiler.py`
- `backend/app/automl/config_schema.py`
- `backend/app/automl/runner.py`
- `backend/tests/agent/test_v22_trial_allocation.py`

前端：

- `frontend/src/types/p0.ts`
- `frontend/src/components/agent/agentPresentation.ts`
- `frontend/src/components/run/AgentRunWorkspace.tsx`
- `frontend/tests/agentV22.test.ts`

## 9. 测试结果

- Backend：`pytest tests -q` → **253 passed**（56.58s）
- Backend：`python -m compileall -q app tests` → **通过**
- Frontend：`npm test` → **97 passed**
- Frontend：`npm run typecheck` → **通过**
- Frontend：`npm run build` → **通过**（1645 modules transformed）
- `git diff --check` → **通过**

覆盖：Delta、Candidate Plan、Compiler、真实 Engine 配额、最佳/落后模型倾斜、Top 接近均衡、参数空间加权、Flash 限制、失败模型 0 Trial、网格不足、总预算、锁定字段、V2-1 和停止条件回归。

## 10. 浏览器人工验收手册

### 场景 A：最佳模型获得更多 Trial

1. 启动前后端，进入“新建自动优化任务”。
2. 上传分类数据，选择至少两个可用模型，设置未能在 Baseline 达到的目标。
3. 授权至少 2 轮及足够 Trial，启动自动优化。
4. 在 Round 2 查看“Trial 分配”卡片。
5. 确认排名第一模型配额通常高于明显落后的模型，且每项有中文原因。
6. 确认 Validator、Compiler 为通过，并显示已在本轮真实 Run 生效。

### 场景 B：Top 模型接近

1. 使用多个结果接近的模型运行 Baseline。
2. 确认 Top 候选配额相对均衡，而非只把预算交给单个模型。

### 场景 C：网格少于配额

1. 选择参数组合较少的线性模型。
2. 确认卡片展示已分配配额，同时提示实际 Trial 以可用组合为准。
3. 在高级运行证据中核对 `allocated`、`available` 与 `actual`，实际消耗不得虚增。

### 场景 D：预算缩减与停止

1. 将总 Trial 授权设为仅略高于 Baseline 消耗。
2. 确认下一轮配额自动缩减且总量不超过剩余预算。
3. 若剩余预算无法执行任何合法组合，确认不创建下一轮，并显示预算不足停止。

### 场景 E：安全边界

1. 对比 Baseline 与 Optimization Candidate Plan。
2. 确认 Target、Group、Metric、Validation 完全不变。
3. 确认 LLM 建议只能形成建议/草案，不能创建 `allocate_model_trials` 或启动 Run。

## 11. 浏览器自动验收说明

当前 Codex 浏览器工具在本线程中仍受 localhost URL 安全策略限制，因此未绕过策略执行自动点击。真实 Engine 集成测试、前端组件测试、类型检查和生产构建均已通过；请按第 10 节完成人工前端验收。
