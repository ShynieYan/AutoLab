# AutoLab Agent-First Product Refocus 实施记录

> 任务：以 Agent 自动优化为核心的主流程重构  
> 日期：2026-07-22  
> 状态：已完成实现与自动化验证，等待前端人工验收

## 1. 新核心产品目标

AutoLab 的默认产品定位已收敛为“Agent 自动优化算法实验”：用户上传结构化数据，确认实验边界并设置目标与预算，由 Agent 建立 Baseline、读取真实 Evaluation 证据、生成下一轮候选方案并持续迭代，直至达到目标或触发停止条件，最后交付最佳模型、报告、代码 Preview 与模型包。

本轮未重开项目、未删除既有后端能力、未新增独立工作台，也未扩展报告、部署目标、时间序列、论文理解或 LLM 自动执行能力。

## 2. 新默认主流程

```mermaid
flowchart LR
  A["新建自动优化任务"] --> B["上传数据"]
  B --> C["数据预处理"]
  C --> D["特征工程"]
  D --> E["Baseline 模型训练"]
  E --> F["结果评估"]
  F --> G{"达到目标或应停止？"}
  G -- "否" --> H["证据驱动的 Agent 动作"]
  H --> I["Candidate Plan 校验、编译与预算预检"]
  I --> J["Optimization Run"]
  J --> F
  G -- "是" --> K["最佳模型与最终输出"]
```

- 首页和侧栏主入口统一为“新建自动优化任务”。
- 新建 Setup 会话默认采用 `agent_optimization`。
- Plan Preview 的主要动作统一为“启动自动优化任务”。
- “仅运行一次”能力未删除，收纳在“专家 / 调试：执行方式”中，并明确不会执行 Agent 优化。
- Round 1 是 Baseline；Round 2 及以后是 Optimization。Baseline 仍使用真实单次 Run 引擎，但普通用户无需理解两种产品概念。

## 3. Run 页面新结构

未增加新页面，现有 Run 模块承担自动优化工作台职责，页面从上到下为：

1. 自动优化任务状态与预算摘要；
2. 六步自动执行流程；
3. Agent 多轮迭代日志；
4. 高级运行证据（默认折叠）；
5. 最终输出区。

原始运行日志、Agent 决策事件和技术协议字段不再作为默认信息主体，但仍保留在高级证据区域，便于审计和问题定位。

## 4. 六步自动执行流程

Run 页面固定展示：数据预处理、特征工程、模型训练、结果评估、自动优化、代码生成。

每一步展示状态、已完成内容或关键结果、风险和下一步动作。状态使用“待执行 / 进行中 / 已完成 / 有风险 / 已跳过”；代码生成只有在自动优化终止且产生最佳模型后才显示为可进入最终输出，未产生最佳模型的终态才标记为跳过。

## 5. Agent 多轮迭代日志

每个 Round 以可读卡片展示：

- Round 编号及 Baseline / Optimization 类型；
- 本轮目标、候选模型、本轮最佳模型和主指标；
- 是否达到目标、相对上轮的变化、是否晋升；
- Agent 为什么调整、采取了什么动作；
- Trial 和运行时间消耗；
- 晋升或拒绝原因；
- 是否继续下一轮及停止原因；
- 已识别但当前没有自动处理动作的 Insight。

动作中文映射为“建立基线实验”“扩大搜索预算档位”“增加候选模型”“淘汰低价值模型”。`quick → standard` 明确显示为“扩大搜索预算档位”，不声称修改了单模型参数搜索空间。

## 6. 自动优化目标设置

普通用户可选择性能优先、稳定性优先、部署优先、自定义四类模板，并设置主指标目标值、最大轮数、最长运行时间、快速 / 标准 / 高级自定义强度，以及是否考虑稳定性和模型大小。

- 快速：最多 2 轮、30 Trial；
- 标准（默认）：最多 3 轮、100 Trial；
- 高级自定义：开放最大 Trial 设置；
- 最大轮数硬上限为 3，总 Trial 硬上限为 100；
- 只有实验方案实际启用了 Flash 限制时，“考虑模型大小”才生成 Flash 硬约束，避免在没有阈值时误拒绝候选。

Dataset、Target、Group、Metric、Validation、Feature 语义和资源约束均保持锁定。试验分配和模型复杂度目前只属于授权边界，不应被理解为已有自动动作。

## 7. 停止条件 V1

已实现并展示以下停止条件：

- 达到用户目标立即停止；Baseline 达标时不进入下一轮；
- 最多 3 轮（包含 Baseline）；
- Session 总 Trial 不超过 100；
- 当前同步轮开始后允许完成，但时间预算不足时不再启动下一轮；
- 连续 2 个有可比结论的优化轮次无明显提升时停止；
- 无合法动作或仅能生成重复动作时停止；
- 连续失败达到 2 次停止；
- 权限、约束、Validator、Compiler 或预算安全边界触发时停止。

每轮记录实际 `trials_consumed` 和 `runtime_minutes`，并汇总进 Session 预算消耗。Trial 表示一组模型与参数配置的一次完整验证，与样本数和 Fold 数无关。

## 8. 证据驱动动作与晋升

第一版动作选择不再只按固定顺序：

1. 存在 Flash 资源风险时，优先淘汰明显不满足约束的候选；
2. 最佳和最差模型差距明显时，优先淘汰低价值模型；
3. Top 模型接近且当前为 quick 时，优先扩大搜索预算档位；
4. 候选模型不足时，尝试从 Registry 增加候选模型；
5. 无可执行变化时诚实停止为“无合法动作”。

候选晋升同时检查：可比性、Evaluation Artifact、required 目标、主指标变化、CV 稳定性和已配置的 Flash 硬约束。未晋升原因会进入 Round 比较结果供前端显示。

当前限制：Agent 还不会真实改写单模型参数搜索空间、Trial 的模型间动态分配、特征语义、验证方法或指标；也不会执行 LLM 建议。未接入动作的 Optimization Insight 只显示为“已识别风险，但当前版本暂无自动处理动作”。

## 9. LLM 与安全边界

LLM / DeepSeek 保持可选建议来源，不是执行器。AI 下一步建议仍需生成 Candidate Draft、进入 Plan Preview，并由用户确认；不能直接启动 Run，也不能直接创建 Agent Action。

所有后续候选方案仍必须经过权限检查、约束验证、Plan Validator、Compiler、预算预检和真实 Run。Agent 不可修改 Dataset、Target、标签、Group、Feature 语义、Metric 或 Validation，不可绕过校验、扩大未授权预算、自动部署或无限迭代。

## 10. 最终输出

自动优化结束后，Run 页集中提供模型对比与评估、最佳模型和目标状态、停止原因、详细报告、模型交付包与 Python 代码、C/C++ 代码 Preview、部署验证入口。

这些能力仍复用 Experiment Detail 的现有 Tab 和受控后端资源；旧 Results、Experiment Detail、History、复现和交付入口继续兼容。本轮没有把 Preview 误标成生产交付能力，也没有删除侧栏旧入口。

## 11. 本任务修改文件

后端：

- `backend/app/agent/schemas.py`
- `backend/app/agent/service.py`
- `backend/tests/agent/test_service.py`
- `backend/tests/agent/test_real_engine_e2e.py`

前端：

- `frontend/src/types/setupV2.ts`
- `frontend/src/types/p0.ts`
- `frontend/src/stores/setupSession.ts`
- `frontend/src/stores/setupSessionPersistence.ts`
- `frontend/src/components/agent/agentSetupDraft.ts`
- `frontend/src/components/agent/agentPresentation.ts`
- `frontend/src/components/setup/ExperimentSettingsPanel.tsx`
- `frontend/src/components/setup/ExperimentLaunchPanel.tsx`
- `frontend/src/components/setup/PlanProposalPanel.tsx`
- `frontend/src/components/setup/experimentLaunchState.ts`
- `frontend/src/components/run/AgentRunWorkspace.tsx`
- `frontend/src/components/home/productEntry.ts`
- `frontend/src/components/ChatSidebar.tsx`
- `frontend/src/pages/HomePage.tsx`
- `frontend/src/styles.css`
- `frontend/tests/agentFirstProduct.test.ts`
- `frontend/tests/agentPresentation.test.ts`
- `frontend/tests/experimentLaunchState.test.ts`
- `frontend/tests/productEntry.test.ts`
- `frontend/tests/setupSession.test.ts`

说明：工作区在本任务开始前已有 P1.7 / P2 Alpha 等未提交改动；本轮保留了它们，没有清理、覆盖或把它们归入本任务实现。

## 12. 测试结果

2026-07-22 本地验证：

| 验证项 | 结果 |
|---|---|
| Agent 后端定向测试 | 19 passed |
| 前端测试 | 94 passed |
| 后端全量测试 | 240 passed |
| `python -m compileall -q app tests` | 通过 |
| `npm run typecheck` | 通过 |
| `npm run build` | 通过，1645 modules transformed |
| 浏览器只读验收 | 通过，控制台 0 error |

覆盖了默认自动优化、专家单次运行、六步流程、Baseline / Optimization、多轮日志、动作中文化、目标达成立即停止、时间 / Trial / 轮次预算、连续两轮无提升、无合法动作、最终输出入口和旧入口回归。

## 13. 浏览器人工验收手册

### A. 默认入口与 Setup

1. 打开 AutoLab 首页，确认标题为“自动优化算法实验”，唯一主卡片为“新建自动优化任务”。
2. 点击主卡片，上传一份合法 CSV / XLSX。
3. 完成数据分析后检查“自动优化目标”：默认模板为性能优先、强度为标准、最多 3 轮 / 100 Trial。
4. 展开“专家 / 调试：执行方式”，确认“仅运行一次”仍存在，且提示不会执行 Agent 自动优化。
5. 切换快速 / 标准 / 高级自定义，确认预算映射和最大值校验正确。

### B. Plan Preview 与启动

1. 生成详细方案并检查 Dataset、Target、Group、Metric、Validation 没有被 Agent 解锁。
2. 确认默认主按钮为“启动自动优化任务”。
3. 启动任务后确认进入现有 Run 页面，而不是新页面。

### C. Run 与停止条件

1. 确认 Run 页显示六个阶段及各自状态、结果、风险和下一步。
2. 确认 Round 1 标记为 Baseline，Round 2+ 标记为 Optimization。
3. 检查每轮模型、指标、达标状态、Agent 分析、动作、提升、晋升、Trial / 时间、继续或停止原因。
4. 使用容易达成的目标验证 Baseline 达标立即停止。
5. 使用极短时间预算验证当前轮完成后不再启动下一轮。
6. 检查 quick → standard 显示“扩大搜索预算档位”。
7. 检查未处理 Insight 明确提示当前版本没有自动动作。

### D. 最终输出与兼容

1. 任务结束后检查模型评估、报告、模型包 / Python、C/C++ Preview 和部署验证入口。
2. 从最终输出进入 Experiment Detail 对应 Tab，确认 `run_id` 未丢失。
3. 从实验中心打开旧单次 Run 和旧 Agent Session，确认概览、Results、复现和资产页面仍可访问。
4. 检查 LLM 建议只能创建 Candidate Draft 并进入 Plan Preview，不能直接启动 Run。

## 验收结论

本轮已将默认产品心智从“单次实验或自主优化二选一”收敛为“默认启动自动优化任务”，并使用现有 Run 页面呈现多轮闭环、证据、停止原因和最终输出。实现仍严格限定在现有 Agent 动作集合与同步执行能力内；更深的参数空间修改、动态 Trial 调度和 LLM 驱动执行不在本轮范围。
