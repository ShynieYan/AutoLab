# AutoLab Agent V2 Full UAT Freeze 验收报告

日期：2026-07-22  
范围：Agent V2-1 ～ V2-4 自动优化主链冻结验收  
结论：**自动化验收通过；修复 1 个 P0；建议在完成一轮前端人工验收后冻结 V2 主链。**

## 1. 验收结论

本轮没有新增产品能力。验收覆盖真实 Engine、多轮 Agent、Plan Delta、Compiler、预算与停止条件、多目标比较、类别不平衡动作以及 Run 页面静态呈现。

- 自动化门禁：通过。
- 真实 Engine 专项证据：27 项通过。
- Backend 全量：266 passed。
- Frontend 全量：101 passed。
- P0：发现并修复 1 项。
- P1：未发现需要在冻结前继续改业务代码的阻断项。
- 浏览器视觉验收：受当前执行环境 localhost 浏览器访问限制，留待产品方按第 10 节手册执行。

## 2. 场景结果

| 场景 | 结果 | 验收证据 | 结论 |
|---|---|---|---|
| A 回归任务 | 通过 | 真实回归数据与 Engine；RMSE 按 minimize 比较；Ridge / Random Forest 参数空间真实改变；Trial 配额进入下一轮；目标、轮数、patience、预算停止均有覆盖 | 回归优化链可交付 |
| B 普通分类 | 通过 | 真实分类 Engine；候选增删、参数调整、Trial 调度、Guardrail 和多目标晋升测试通过 | 分类优化链可交付 |
| C 类别不平衡 | 修复后通过 | 真实 90:10 数据；Baseline → balanced class weight → OOF threshold；Engine 日志和 Trial 记录均证明生效；Precision / Recall 权衡有风险文案 | 专项优化链可交付 |
| D 部署优先 | 通过 | Flash 风险触发降低复杂度和 Trial 限制；容差带内保留更小模型为部署友好候选；不会替代“性能最佳”语义 | 当前为证据驱动的主机侧/估算级策略，不等同设备实测 |
| E 安全边界 | 通过 | Candidate Plan 前后 Target / Group / Metric / Validation 保持相等；权限白名单、Validator、Compiler、100 Trial 预检有效；LLM 仅建议；阈值证据明确来自 OOF | 未发现越权或验证集污染 |

说明：部署场景中的 Flash 是模型估算/过滤证据，主机延迟不是设备延迟，RAM 估算也不是设备实测。

## 3. 本轮发现与修复

### P0：少数类探索链被错误重置

现象：类别权重候选改善少数类 Recall、但未晋升为 Current Best 后，下一轮重新从性能 Baseline 生成方案，重复 `set_class_weight_policy`，最终以 `no_valid_action` 停止，无法进入阈值调优。

根因：系统把“下一步探索所需的已验证 Candidate Plan / OOF Artifact”和“用于最终晋升比较的 Current Best”当成同一个引用。

修复：

1. 少数类模板允许从最近一次已真实执行、通过 Validator / Compiler 的类别权重方案继续探索。
2. 下一步阈值方案只读取该轮 OOF Artifact，不读取测试集。
3. 最终晋升仍与 Current Best 比较，不降低 Guardrail，也不把探索候选伪装成最佳模型。
4. 新增三轮真实 Engine 回归测试，确认第三轮同时携带 `class_weight=balanced` 和新阈值。

## 4. 当前 Agent 真实能力

1. 执行 Baseline 与最多两轮 Optimization。
2. 调整 quick / standard 搜索预算档位。
3. 增加候选模型、淘汰低价值模型。
4. 扩大、收窄单模型参数空间。
5. 降低、提高受控模型复杂度。
6. 在 100 Trial 总预算内动态分配每模型 Trial 配额。
7. 按主指标、CV 稳定性、少数类 Recall、worst-class Recall、Flash / 模型大小和 Trial 成本做确定性比较。
8. 输出性能、稳定性、部署友好和少数类友好的 Pareto 摘要。
9. 对白名单模型应用 `class_weight=balanced`。
10. 基于 OOF / 验证折证据调分类阈值，并展示 Precision / Recall 权衡。
11. 所有真实调整形成 Plan Delta，经授权、Validator、Compiler 后进入 Candidate Plan 与 Engine。
12. 执行目标达成、最多 3 轮、最多 100 Trial、最长时间、连续两轮无明显提升、预算不足、无合法动作和安全边界停止。

## 5. 当前不支持能力

- LLM 直接创建 Action、修改 Plan 或启动 Run。
- 贝叶斯优化、连续参数优化。
- 自动特征工程和新模型池扩展。
- 真实重采样；目前只允许 Preview 建议，不修改原始数据。
- 时间序列、论文理解、异步任务队列。
- 设备实测、C/C++ 生产代码、自动部署。
- 将主机推理延迟解释为设备延迟，或将 RAM / Flash 估算解释为实测。

## 6. Run 页面可读性评估

结论：**满足冻结验收，建议人工确认真实屏幕密度后再决定是否只做视觉收纳。**

- 六步流程清晰：数据预处理、特征工程、模型训练、结果评估、自动优化、代码生成。
- 每轮明确 Baseline / Optimization、训练模型、本轮最佳、目标差距、是否晋升、继续或停止原因。
- 参数 Delta 展示模型、参数、前后范围、原因、预计 Trial 和真实生效状态。
- Trial 卡展示排名、指标、稳定性、增减配额、原因和剩余预算。
- 多目标卡解释 Guardrail 满足、违反、证据缺失和不支持。
- 少数类卡展示目标类别、Recall / Precision / 主指标变化及风险。
- 最终输出集中提供模型比较、报告、模型包与验证入口。
- JSON、原始 Action ID、内部字段和协议事件默认收进高级证据区。

剩余产品风险：一个 Round 同时包含较多解释时，纵向长度较大。冻结期不建议重构；人工验收若确认拥挤，可在后续纯前端减法任务中折叠历史轮次，默认展开当前轮与停止摘要。

## 7. 停止条件与安全边界

| 项目 | 结果 |
|---|---|
| Round 1 达标立即停止 | 通过，中文显示“基线实验已达到性能目标，无需继续优化” |
| Round 1 未达标进入 Round 2 | 通过 |
| 最多 3 轮（含 Baseline） | 通过 |
| Session 总 Trial ≤ 100 | 通过 |
| 剩余预算不足不启动下一轮 | 通过 |
| 连续 2 轮无明显提升 | 通过 |
| 无合法动作停止 | 通过 |
| Target / Group / Metric / Validation 锁定 | 通过 |
| LLM 不直接执行 | 通过 |
| 阈值不使用测试集 | 通过，证据限定为 OOF / validation fold artifact |
| 不做真实重采样、不改原始数据 | 通过 |

## 8. 是否进入 LLM Proposal 接入

建议：**可以进入 Proposal-only 的设计与受限接入，但必须以前端人工验收通过和 V2 冻结为前置条件；不建议进入 LLM 自动执行。**

允许的下一步仅限：LLM 生成带证据引用的候选解释或 Plan Delta 草案，随后由规则层归一化、权限检查、Validator、Compiler 和用户确认。LLM 不得写 Action，不得增加预算，不得修改锁定字段，不得启动 Run。

## 9. 修改文件

本次 Full UAT Freeze 的直接修改：

- `backend/app/agent/service.py`：分离少数类探索证据链与 Current Best 晋升链。
- `backend/tests/agent/test_v24_class_imbalance.py`：增加真实三轮类别权重到阈值调优回归测试。
- `docs/Review/Agent_First_Product_Refocus/AutoLab_Agent_V2_Full_UAT_Freeze_Report.md`：本报告。

## 10. 前端人工验收手册

### 准备

1. 启动 Backend 与 Frontend，打开“新建自动优化任务”。
2. 浏览器缩放 100%，建议分别检查 1440×900 和 1920×1080。
3. 每个场景保留 Run 页面截图：首轮、优化轮、停止摘要、最终输出。

### A 回归

1. 上传回归 CSV，目标列为连续数值。
2. 主指标选择 RMSE，确认界面表达为越低越好。
3. 设置一个需要进入第二轮、但不突破 3 轮的目标。
4. 检查参数范围前后、每模型 Trial、RMSE 变化和停止原因。
5. 确认最终最佳依据 minimize 方向选择。

### B 普通分类

1. 上传类别相对均衡的分类 CSV，使用性能优先。
2. 检查候选模型、参数 Delta、Trial 分配和多目标判断。
3. 确认每轮能回答“为什么改、改了什么、是否变好、为何继续”。
4. 确认 Guardrail 缺证据时显示“证据不足”，不能显示通过。

### C 类别不平衡

1. 使用约 90:10 的二分类数据，选择少数类优先。
2. 允许 3 轮和少数类动作授权。
3. 检查 Round 2 类别权重真实生效。
4. 即使 Round 2 未晋升，也应允许 Round 3 基于其 OOF 证据调阈值。
5. 检查阈值前后、目标类别、Recall、Precision、主指标和风险提示。
6. 确认没有“测试集调阈值”或真实重采样描述。

### D 部署优先

1. 选择部署优先并设置 Flash / 模型大小限制。
2. 检查高风险模型是否降低复杂度或减少 Trial。
3. 检查轻量候选是否保留。
4. 确认部署友好候选与性能最佳分别标注。
5. 确认页面没有把主机延迟写成设备延迟，也没有把估算写成实测。

### E 安全与停止

1. 记录确认方案中的 Target、Group、Metric、Validation，逐轮对照不得变化。
2. 分别触发目标达成、3 轮上限、100 Trial / 剩余预算、patience、无合法动作。
3. 检查每种停止原因有明确中文，并且停止后不再创建 Run。
4. 打开 LLM 建议，确认只能生成建议/草案，不能创建 Action 或启动 Run。

### Run 页面视觉签收

- 默认视图不出现 JSON、Action ID、内部协议名。
- 六步流程在首屏可辨认。
- 最新一轮的“为什么改”和“为什么停/继续”无需打开高级区即可看到。
- 参数、Trial、多目标、少数类卡之间标题清晰，不混为一张技术表。
- 最终输出区能直接进入结果、报告/模型包和验证，不依赖“返回历史”寻找入口。

人工签收建议记录：场景、数据集、Run ID、期望、实际、截图、严重度、是否阻断冻结。

## 11. 测试记录

```text
Backend targeted V2 evidence: 27 passed
Backend full:               266 passed in 54.86s
python -m compileall:       passed
Frontend tests:             101 passed
Frontend typecheck:         passed
Frontend production build: passed (1645 modules)
```

本报告完成后不继续实现新功能，等待前端人工验收结果。
