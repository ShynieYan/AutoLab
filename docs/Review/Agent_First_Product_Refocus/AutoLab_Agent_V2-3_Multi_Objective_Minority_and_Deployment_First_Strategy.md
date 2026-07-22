# AutoLab Agent V2-3：多目标优化、少数类指标与部署优先策略

日期：2026-07-22

## 1. 完成总结

V2-3 已将 Agent 晋升判断从“只比较主指标”升级为基于真实 Evaluation Artifact 的确定性多目标判断。新增五种目标模板、四态 Required Guardrail、少数类/最差类别 Recall、部署容差带决策和四类 Pareto 候选摘要。

V2-1 参数空间调整和 V2-2 Trial 配额仍走原 Candidate Plan → Validator → Compiler → Engine 链路。Dataset、Target、Group、Metric、Validation、原始标签继续锁定，LLM 不能创建 Action 或启动 Run。

## 2. 优化目标模板

| 模板 | 主判断 | Required Guardrail | 次级偏好 |
|---|---|---|---|
| 性能优先 | 主指标有效提升 | Artifact、可比性 | 稳定性和资源仅作为风险信息，不无条件阻止主指标晋升 |
| 稳定性优先 | 主指标不能无意义下降 | Artifact、可比性、CV std 不明显恶化 | 更低 CV std、较低复杂度、收窄搜索和受控 Trial |
| 少数类优先 | 主指标与少数类共同判断 | Artifact、可比性、minority recall、worst-class recall | 保留少数类表现较好模型，降低落后模型 Trial |
| 部署优先 | 主指标在容差带内可比较部署偏好 | Artifact、可比性、Flash/模型大小 | 更小、更稳定模型；不把它伪装为性能最佳 |
| 自定义 | 用户组合 primary / required / secondary | 按已冻结 Objective 和 Constraint | 高级用户配置 |

普通用户只看到中文模板及一句说明。协议随 Goal 保存为 `optimization_template`，不会改变已锁定 Metric。

## 3. Guardrail 协议

每项 Guardrail 包含：

- `guardrail_id`、中文 `label`
- `status`: `satisfied` / `violated` / `evidence_missing` / `unsupported`
- `actual_value`、`threshold`、`class_label`
- `reason`
- `required`

检查项包括主目标、Evaluation Artifact、与 Current Best 的可比性、minority recall、worst-class recall、CV 稳定性及 Flash/模型大小。

`evidence_missing` 和 `unsupported` 都不会被视为满足 Required Guardrail。缺失时统一解释：“证据不足，无法确认该约束是否满足。”

## 4. Minority / Worst-class Recall

指标直接从 Evaluation Artifact 的 `class_metrics` 计算：

- `minority_recall`：真实 support 最少类别的 Recall；support 相同时按 Artifact 稳定类别顺序选择。
- `worst_class_recall`：所有有 Recall 证据类别中的最低值。
- `positive_class_recall`：仅当 Artifact 明确提供 `positive_label` 时计算。

每项同时保存对应类别 label。若无法确定正类，不猜测正类，只使用 minority/worst-class Recall。

少数类优先模板默认禁止相对 Current Best 明显下降。例如从 0.78 降至 0.62，即使主指标提高也不自动晋升。

## 5. 多目标晋升逻辑

顺序如下：

1. 检查 Dataset、Metric、Validation 是否可比。
2. 检查 Evaluation Artifact 是否存在。
3. 检查模板和用户配置的 Required Guardrails。
4. 比较锁定的 Primary Objective。
5. 主指标位于容差带内时，按模板考虑 CV std 和 Flash/模型大小。
6. 任一 Required Guardrail 为 violated、evidence_missing 或 unsupported 时不自动晋升。

部署优先允许主指标略低但仍在容差带内、且模型明显更小或稳定的候选晋升为 Current Best 的后续搜索父方案。该候选同时标记 `deployment_friendly`，UI 明确说明“不宣称为性能最佳”。

没有目标设备证据时，不使用或虚构设备延迟。当前主机延迟也不会被标记为设备延迟；RAM 估算不会被标记为实测。

## 6. Pareto 候选摘要

Session 完成后基于所有真实 Round Candidate 生成四类确定性摘要：

- 性能最佳候选：锁定主指标最佳。
- 稳定性最佳候选：CV std 最低。
- 部署友好候选：已有 Flash 证据中体积最小。
- 少数类表现最佳候选：minority recall 最高。

每类都保留 Round、Run、模型、数值和原因。没有证据时显示：“证据不足，暂无法给出该候选。”这不是复杂 Pareto 优化算法，也不改变最终性能最佳的语义。

## 7. Agent 动作与 Trial 联动

- 性能优先继续使用扩大搜索空间、增加 Trial、适度提高复杂度等 V2-1/V2-2 动作。
- 稳定性优先在 CV 波动较高时优先降低复杂度或收窄搜索空间。
- 少数类优先不因主指标差距直接淘汰候选；Trial 调度从每个模型 Artifact 读取 minority recall，领先模型增加权重，明显落后模型减少配额。
- 部署优先把资源风险前置，优先降低复杂度，并通过 V2-2 调度限制高风险模型 Trial。
- 没有合法动作时保留风险说明，不生成虚假 Action。

## 8. Run 页面

每轮新增“多目标判断”卡片，中文展示：

- 当前优化模板
- 主目标状态
- 少数类/最差类别 Recall 和类别 label
- CV 稳定性
- Flash/模型大小
- satisfied / violated / evidence_missing / unsupported 的中文状态
- 晋升或拒绝原因
- 部署友好但非性能最佳的说明

最终输出区新增“Pareto / 多候选摘要”。默认不展示 JSON、内部 ID 或协议字段。

## 9. 当前仍不支持

- LLM Agent 自动执行
- 贝叶斯优化、连续参数优化
- 自动特征工程或新模型池
- 少数类重采样、类别权重自动修改、阈值调优
- 复杂 Pareto 前沿搜索
- 目标设备延迟、RAM 或功耗实测
- 自动部署、异步队列、生产级 C/C++

## 10. 修改文件

后端：

- `backend/app/agent/multi_objective.py`
- `backend/app/agent/schemas.py`
- `backend/app/agent/service.py`
- `backend/tests/agent/test_v23_multi_objective.py`

前端：

- `frontend/src/types/p0.ts`
- `frontend/src/types/setupV2.ts`
- `frontend/src/components/agent/agentSetupDraft.ts`
- `frontend/src/components/setup/ExperimentSettingsPanel.tsx`
- `frontend/src/components/run/AgentRunWorkspace.tsx`
- `frontend/tests/agentV23.test.ts`

## 11. 测试结果

- Backend：`pytest tests -q` → **261 passed**（55.68s）
- Backend：`python -m compileall -q app tests` → **通过**
- Frontend：`npm test` → **99 passed**
- Frontend：`npm run typecheck` → **通过**
- Frontend：`npm run build` → **通过**（1645 modules transformed）

专项覆盖 minority/worst-class/explicit-positive Recall、少数类 Guardrail、稳定性阻断、部署容差带、证据缺失、unsupported、性能模板、Pareto，以及 V2-1/V2-2 与既有安全停止条件的全量回归。

## 12. 浏览器人工验收手册

### 场景 A：模板入口

1. 新建自动优化任务，进入“设置 Agent 的目标与预算”。
2. 确认展示性能优先、稳定性优先、少数类优先、部署优先、自定义五个中文模板。
3. 切换模板后重新确认授权，Metric、Target、Group、Validation 不得改变。

### 场景 B：少数类恶化阻止晋升

1. 上传类别不平衡分类数据，选择少数类优先。
2. 运行至少两轮，让候选主指标提高但少数类 Recall 下降超过容差。
3. 在 Round 卡片确认类别 label、前后 Recall、状态“违反”。
4. 确认页面解释“分数更高，但少数类变差，所以没有自动晋升”。

### 场景 C：稳定性优先

1. 选择稳定性优先并运行多轮。
2. 候选 CV std 明显恶化时，确认 Guardrail 为“违反”，候选不晋升。
3. 检查下一动作优先降低复杂度、收窄范围或限制高波动模型 Trial。

### 场景 D：部署优先

1. 在实验设置中启用明确 Flash 限制并选择部署优先。
2. 主指标接近时，确认较小且满足限制的模型被标记为部署友好候选。
3. 确认页面明确“不宣称为性能最佳”。
4. 确认没有把主机延迟写成设备延迟，没有把 RAM 估算写成实测。

### 场景 E：证据缺失

1. 使用缺少完整 Evaluation Artifact 的历史/失败候选。
2. 确认相关 Guardrail 显示“证据不足”或“当前不支持”，不得显示“满足”。

### 场景 F：最终多候选摘要

1. 自动优化完成后查看最终输出。
2. 核对性能、稳定性、部署、少数类四类候选及其 Round/模型/解释。
3. 无证据类别应显示“证据不足，暂无法给出该候选”。

## 13. 浏览器自动验收说明

当前 Codex 浏览器工具在本线程仍受 localhost URL 安全策略限制，未绕过策略执行自动点击。真实 Artifact 计算、Agent Comparison、前端组件、类型检查和生产构建均已自动验证；请按第 12 节完成前端人工验收。
