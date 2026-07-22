# AutoLab Agent V2 Core Freeze Notes

- 冻结候选名称：`v2-agent-core-freeze`
- 文档日期：2026-07-22
- 当前分支：`p1.7`
- 冻结对象：Agent V2 自动优化主链
- 冻结状态：人工验收通过，自动化测试通过，待本地提交与版本标记
- 远程状态：本次未提交、未创建 Tag、未推送远程仓库

## 1. 当前版本目标

AutoLab Agent V2 Core 的目标是为结构化表格分类与回归任务提供一个受约束、可审计、能够真实影响下一轮 Engine Run 的自动优化闭环：

> 创建自动优化任务 → 确认不可变实验约束 → Baseline → Evaluation / Insight → 生成受控调整 → Validator / Compiler → Optimization Round → 多目标比较 → 停止 → 输出最佳候选与实验资产。

本次冻结不引入新功能，不修改训练算法，不扩大模型池或 LLM 权限。冻结的重点是保存已经完成人工验收的产品行为、执行边界和测试基线。

## 2. 用户主流程

1. 用户从首页进入“新建自动优化任务”。
2. 上传结构化表格数据并完成数据分析。
3. 设置 Target、可选 Group、Metric、Validation、优化目标模板和总预算。
4. 在详细方案中查看执行前检查并确认不可变方案。
5. 用户授权并启动自动优化任务。
6. Round 1 执行 Baseline；若已达目标则立即停止。
7. 未达目标且预算允许时，Agent 根据真实 Evaluation / Insight 生成下一轮候选方案。
8. Candidate Plan 经权限检查、Validator 和 Compiler 后，进入 Round 2/3 Optimization。
9. Run 工作台展示参数调整、Trial 分配、多目标判断、少数类优化以及继续/停止原因。
10. 任务停止后展示当前最佳、性能/稳定性/部署/少数类候选，以及报告、模型交付和复现入口。

## 3. Agent V2 当前真实能力

### 3.1 Baseline 与多轮闭环

- Round 1 固定为 Baseline。
- Round 2 及以后标记为 Optimization。
- Baseline 未达标且预算允许时可以真实创建并执行下一轮。
- 每轮结果进入 Evaluation、Insight、Candidate Comparison 和下一轮决策。
- Candidate Plan 必须经 Validator、Compiler 和预算预检，不能只在页面显示调整。

### 3.2 模型候选与搜索预算

- 可以增加已授权且已注册的候选模型。
- 可以淘汰持续低价值、失败或不可执行模型。
- 可以执行 `quick → standard` 搜索预算升级。
- 不会越过现有 Model Registry 增加新模型类型。

### 3.3 模型级参数空间与复杂度

- 支持扩大、收窄单模型参数搜索范围。
- 支持降低、提高受控模型复杂度。
- 参数名、取值类型、默认范围和安全边界来自参数协议白名单。
- 每次调整形成 Plan Delta，记录模型、参数、前后范围、原因、证据、Trial 变化和校验结果。
- Candidate Plan、Compiler 与下一轮 Engine 使用调整后的真实参数空间。

### 3.4 动态 Trial 分配

- 支持为不同模型分配不同 `trial_quota`。
- 当前最佳和相近 Top 候选可获得更多 Trial。
- 明显落后、失败、不可执行或被过滤模型可减少至 0 Trial。
- 参数空间扩大后的模型可获得额外搜索预算。
- Flash 高风险模型的 Trial 可以受到限制。
- 参数组合少于配额时记录实际执行数量。
- Agent Session 总 Trial 不超过用户授权上限和 100 Trial 硬上限。

### 3.5 多目标晋升判断

- 提供性能优先、稳定性优先、少数类优先、部署优先和自定义目标模板。
- 晋升前检查可比性、Evaluation Artifact 和 required guardrails。
- 支持主指标、minority recall、worst-class recall、CV 标准差、Flash/模型大小和 Trial 成本证据。
- Guardrail 使用 `satisfied / violated / evidence_missing / unsupported` 四态；缺少证据不会默认通过。
- 主指标容差带内可按稳定性、模型大小、Trial 数、主机推理证据和模型复杂度排序。
- 能生成性能最佳、稳定性最佳、部署友好和少数类表现最佳候选摘要。
- 部署友好候选不会被错误描述为性能最佳；主机延迟不会冒充设备延迟。

### 3.6 少数类与类别不平衡专项优化

- 从 OOF / Evaluation Artifact 计算 minority recall、worst-class recall 和可明确识别时的 positive-class recall。
- 支持白名单模型的 `class_weight=balanced` 类别权重策略。
- 类别权重进入 Candidate Plan 并真实影响下一轮 Engine。
- 支持基于 OOF/验证证据的二分类阈值调优。
- 阈值 Delta 记录目标类别、前后阈值、Recall/Precision/主指标变化和风险。
- 阈值调优不使用测试集，不修改原始数据或标签。
- 重采样仅为 Preview 建议，不执行真实重采样，不污染验证 Fold。

### 3.7 Validation 与医疗分组验证

- 支持 K-Fold、Stratified K-Fold、Group K-Fold 和 Leave-One-Group-Out。
- 分类和回归均可真实执行 Leave-One-Group-Out / LOSO。
- Group 强制排除在模型特征之外。
- LOGO Fold 数等于唯一 Group 数，并进入训练成本估算。
- Agent 不得修改已确认的 Validation，也不会把 LOGO 静默降级。

### 3.8 停止条件

- 达到性能目标立即停止。
- Baseline 达标时显示无需继续优化。
- 最多 3 轮，包含 Baseline。
- Agent Session 总 Trial 不超过 100 及用户授权预算。
- 预算不足时不启动下一轮。
- 最长运行时间限制。
- 连续 2 轮无明显提升时 patience stop。
- 无合法动作时停止。
- 安全边界或 Validator / Compiler 不通过时停止。
- 停止原因在 Run 工作台以中文解释。

### 3.9 安全边界

Agent 不能自动修改：

- Dataset、原始数据或原始标签；
- Target、Group、Feature 语义；
- Metric、Validation；
- 用户授权的总预算；
- 未注册模型或未授权参数；
- 部署状态。

LLM 只能提供建议或草稿，不能直接创建 Agent Action、修改 Candidate Plan 或启动 Run。所有真实动作必须经过权限、Validator、Compiler 和预算检查。

## 4. 当前仍不支持的能力

- LLM 自动创建或执行 Agent Action；
- LLM 自动启动 Run；
- 自动特征工程；
- 时间序列任务；
- 论文理解；
- 贝叶斯优化或连续参数优化；
- 异步任务队列和分布式调度；
- 真实设备性能测试；
- 将主机延迟当作设备延迟；
- 将 RAM 估算当作实测；
- C/C++ 生产级推理代码；
- ONNX / TFLite 生产交付；
- 生产化重采样；当前仅允许受控 Preview 建议。

## 5. 人工验收结论

2026-07-22，产品方完成 Agent V2 前端人工验收，结论为“未发现明显问题”。验收覆盖自动优化主流程、Run 多轮展示、停止原因、最终输出入口以及 LOGO 验证策略问题修复。

冻结结论：当前 Agent V2 主链适合作为 Core Freeze Candidate。由于工作区尚有未提交变更，当前状态是逻辑与测试冻结，而不是已经形成不可变 Git 提交的正式 Release Tag。

## 6. 自动化测试结果

本次 Freeze 检查在 2026-07-22 重新执行：

| 检查 | 结果 |
|---|---:|
| Backend `pytest tests -q` | 272 passed |
| Backend `python -m compileall -q app tests` | passed |
| Frontend `npm test` | 101 passed |
| Frontend `npm run typecheck` | passed |
| Frontend `npm run build` | passed，1646 modules transformed |

生产构建输出约为：JavaScript 369.52 kB，CSS 89.61 kB；构建过程无错误。

## 7. Git 与工作区状态

- 当前分支：`p1.7`
- 当前工作区：存在未提交改动
- `git status --porcelain`：文档创建前为 118 条记录；创建本 Freeze Notes 后至少增加 1 条未跟踪记录
- 本次未执行 `git add`
- 本次未执行 `git commit`
- 本次未创建 Git Tag
- 本次未执行 `git push`
- 本次未上传远程仓库

### 7.1 修改范围清单

当前未提交工作区不是仅由本次 Freeze 任务产生，而是包含 Agent V2、P1.7、P2 Alpha、LOGO 和人工验收修复的累计改动。主要范围如下：

- 后端 Agent：`backend/app/agent/`、`backend/app/api/routes_agent.py`
- Engine 与 Evaluation：`backend/app/automl/`、`backend/app/evaluation/`
- Planner / Validator / Compiler：`backend/app/planner/`
- Setup / Confirmed Plan：`backend/app/setup/`
- Run / Results / History：`backend/app/run/`、`backend/app/results/`、`backend/app/history/`
- 交付、复现、智能结论和工作区：`backend/app/delivery/`、`backend/app/intelligence/`、`backend/app/workspace/`
- P2 Preview 能力：`backend/app/llm/`、`backend/app/advisor/` 及相关 API routes
- 后端测试：`backend/tests/agent/`、`automl/`、`setup/`、`run/`、`history/`、`delivery/` 等
- 前端 API、状态与类型：`frontend/src/api/`、`stores/`、`types/`
- 前端 Agent 工作台与设置：`frontend/src/components/agent/`、`run/`、`setup/`
- 前端页面：首页、实验设置、Run、Results、Experiment Detail、History、Settings
- 前端测试：Agent V2-1/V2-2/V2-3/V2-4、产品入口、Setup、交付、P2 Preview 等
- 启动器：`run_autolab.py`
- 文档与 UAT 数据：`docs/Review/`、`workspace/demo_data/`

如要形成可审计的正式冻结提交，应先人工复核完整 `git status --short`，确认这些累计改动都属于预期范围，再统一提交；不要把运行产物、私密配置或临时工作区文件加入版本控制。

## 8. 已知限制与冻结约束

1. 自动优化最多 3 轮、100 Trial，适合本地可解释优化，不是无限或大规模搜索系统。
2. 多目标优化采用确定性规则和候选摘要，不是复杂 Pareto 优化算法。
3. 少数类阈值调优依赖可用的 OOF 分数证据；证据缺失时必须停止或标记不可用。
4. Flash 使用序列化模型对象测量；RAM、目标设备延迟仍没有实测证据。
5. LOGO 的训练成本随 Group 数增加，较多 Group 会显著增加模型拟合次数。
6. LLM 仍保持 Proposal-only，不进入自动执行链。
7. 当前工作区未提交，尚不能仅凭 Git commit hash 完整复现本冻结候选。

## 9. 本地版本命名建议

推荐：`v2-agent-core-freeze`

原因：这是内部冻结基线而非已经发布的正式语义版本，名称能明确表达 Agent Core 的冻结性质。`v2.0-agent-core` 更适合在完成干净提交、版本迁移说明和正式 Release 后使用。

建议后续由用户确认后执行：

1. 人工检查所有未提交文件及敏感信息；
2. 创建一个只包含预期改动的本地提交；
3. 在该提交上创建本地 annotated tag `v2-agent-core-freeze`；
4. 暂不推送远程，直到产品方批准。

## 10. 后续建议

### 首选任务：Freeze Hardening

- 将累计未提交变更整理成可审计提交；
- 固化 UAT 数据和最短人工回归清单；
- 增加冻结版本/能力标识，避免旧后台进程被误复用；
- 对关键 Agent 协议建立兼容性测试；
- 只修复 P0/P1，不进入新功能开发。

### 暂不建议进入

- LLM Proposal 自动执行；
- 新任务类型、新模型池或新优化算法；
- 时间序列、论文理解、异步队列；
- 设备实测、C/C++ 生产代码和新部署代码目标。

在冻结提交与回归清单形成之前，建议继续暂停 Agent V2 之外的新功能开发。
