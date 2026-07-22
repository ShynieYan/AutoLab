# AutoLab Agent 自动优化真实验收与策略缺口收口报告

> 日期：2026-07-22  
> 范围：Agent 真实多轮闭环、停止条件、策略动作、Run 页面解释  
> 结论：通过；发现的 P0/P1 缺口已修复，等待前端人工验收

## 1. 验收结论

AutoLab 当前能够使用真实数据和真实 Engine 完成：

`Baseline 训练 → Evaluation → Insight/规则分析 → Candidate Plan 变更 → 权限/约束/Validator/Compiler/预算预检 → 下一轮真实 Run → 比较与晋升/停止`

本轮没有新增 P2 功能，没有修改模型池或训练算法，没有扩展 LLM、报告、部署代码、时间序列或论文理解能力。

## 2. 七个验收场景

| 场景 | 验证方式 | 结果 | 关键证据 |
|---|---|---|---|
| 1. Baseline 已达标 | 真实 CSV + 真实 Engine + 浏览器 | 通过 | 只产生 Round 1；页面显示“基线实验已达到性能目标，无需继续优化。” |
| 2. Baseline 未达标进入 Round 2 | 真实分类/回归 Engine 测试 | 通过 | Round 2 为 Optimization；Candidate Plan 和 Executable Plan 均变化，第二次 Run 真实执行 |
| 3. 最多 3 轮 | 真实 Engine | 通过 | Round 编号严格为 1、2、3；停止证据包含 `limit=max_rounds`；不创建第 4 轮 |
| 4. 100 Trial | 真实 Engine + 预算门禁测试 | 通过 | Session Trial 与 Run Artifact 中真实 trial 数一致且不超过 100；预估下一轮超出剩余额度时 Run 不创建 |
| 5. 连续 2 轮无明显提升 | 真实 Engine | 通过 | Baseline 后执行两个互不重复的 Optimization 动作；停止原因为 `no_meaningful_improvement`，证据为后两轮 ID |
| 6. 无合法动作 | Service 集成测试 | 通过 | 动作已耗尽或重复且无替代动作时停止；不伪造新 Round/Run |
| 7. 安全边界 | Service、真实 Executable Plan、前端 API 测试 | 通过 | Target、Group、Metric、Validation 保持一致；Group 不一致在 Session 创建前被拒绝；LLM 建议只能进入 Candidate Draft/Plan Preview |

## 3. 浏览器真实验收记录

使用仓库内非敏感数据 `workspace/demo_data/uat_regression.csv`，从首页完整操作：

1. 新建自动优化任务；
2. 上传数据并完成数据分析；
3. 目标变量选择 `target`；
4. 自动优化使用标准强度：最多 3 轮 / 100 Trial；
5. 设置 RMSE 目标 `≤ 100`；
6. 确认不可变方案并启动自动优化任务；
7. 真实 Engine 完成 Baseline。

实际结果：

- Session：`session_201fa4d268534c1eabbcc3052fa20d3b`
- Round：1 个，类型为 Baseline
- 训练模型：岭回归、随机森林回归、支持向量回归
- 最佳模型：岭回归
- RMSE：0.2629
- Trial：17 / 100
- 真实墙钟训练时间：约 0.09 分钟
- 目标：≤ 100，状态为“已达到”
- 停止说明：“基线实验已达到性能目标，无需继续优化。”
- 控制台错误：0

## 4. 发现的问题

### P0：未达标目标阻断中间候选晋升

旧前端把性能目标保存为同指标的 `required` Objective。后端原逻辑要求 `required_objectives_satisfied=true` 才能晋升，导致“指标有真实提升、但尚未达到最终目标”的候选无法成为 Current Best。下一轮可能继续从 Baseline 生成重复方案，破坏渐进优化闭环。

### P1：patience 在真实三轮流程中不可达

未晋升时 Parent Plan 仍是 Current Best，策略可能再次生成同一动作并提前停止为重复/无合法动作；同时第 3 轮后轮次上限优先于 patience，页面只能看到预算耗尽。

### P1：目标值和达标状态读取错误

Run 页只读取 `primary` Objective。旧 Session 的目标值保存在同指标 `required` Objective 时，页面显示“持续优化”，并可能错误显示未达标。

### P1：停止原因过于泛化

`goal_achieved`、`budget_exhausted` 等只显示通用短语，不能区分 Baseline 达标、轮次上限、Trial/时间不足和连续两轮无提升。

### P1：运行时间消耗低估

原逻辑使用排名中各模型最佳结果的 fit time 汇总，不能覆盖本轮所有搜索和处理时间，可能低估 Session 时间预算。

### 安全边界缺口：Group 未在 Session 创建时核对

Dataset ID 和 Target 已核对，但 Goal 中的 Group 未与 Confirmed Plan 对比。

## 5. 已修复问题

1. 新 Session 将目标阈值直接放入唯一的 `primary` Objective；保留旧协议兼容。
2. 对旧 Session：同主指标的性能目标尚未达成不再阻止“真实有效提升”的候选晋升；其他指标的硬性 required 目标仍必须满足。
3. 候选未晋升且首选动作重复时，策略尝试下一个基于证据、已授权且真实可执行的动作；没有替代动作才停止。
4. Trial/时间耗尽仍优先关闭下一轮门禁；完成两次独立无提升后优先显示 patience；否则第 3 轮显示轮次上限。
5. Runtime 改为本轮真实墙钟时间，保证当前同步轮完成后正确决定是否允许下一轮。
6. Session 创建增加 Group 一致性校验。
7. Run 页兼容 primary/旧 required 目标，新增“距离目标”。
8. 增加精确中文停止说明：
   - 基线实验已达到性能目标，无需继续优化。
   - 已达到最多 3 轮限制，自动优化停止。
   - 预算不足，自动优化停止。
   - 连续 2 轮无明显提升，自动优化停止。
   - 未发现可执行的下一轮优化动作。
9. 明确 Insight 优先于通用分差启发式；Top 模型接近时 quick→standard 优先执行。

## 6. Agent 当前真实能优化什么

### 扩大搜索预算档位

`quick → standard` 会真实修改 Candidate Plan 的 `trial_budget`，重新经过 Validator 和 Compiler；真实 Engine 下一轮使用 standard 参数网格，实际 Trial 数高于 quick。

### 增加候选模型

从现有统一 Model Registry 选取已存在且可用的模型加入 Candidate Plan。下一轮 Executable Plan 和 Run ranking 中真实出现新增模型。

### 淘汰低价值模型

根据真实 Evaluation ranking/分差或 Flash 风险，从 Candidate Plan 删除低价值模型。下一轮 Run 的训练模型集合真实减少。

### 证据驱动动作选择

- Flash 风险：优先移除明显超限候选；
- Top 模型接近：优先扩大搜索预算档位；
- 模型差距明显：淘汰低价值模型；
- 候选不足：增加候选模型；
- 首选动作已执行：寻找另一个已授权、有实际 Plan Delta 的动作；
- Insight 无对应动作：显示“已识别风险，但当前版本暂无自动处理动作。”

## 7. Agent 当前还不能优化什么

- 不会修改单模型参数搜索空间边界；“扩大搜索预算档位”只是 quick→standard。
- 不会动态分配不同模型之间的 Trial。
- 不会自动降低模型复杂度。
- 不会改变数据、原始标签、Target、Group、Feature 语义、Metric 或 Validation。
- 不会改变模型池；只能使用现有 Registry 中已有可用模型。
- 不会让 LLM 创建 Agent Action 或直接启动 Run。
- 不执行异步大规模调度、自动部署、设备实测或生产级 C/C++ 生成。

## 8. Run 页面验收

真实页面已确认展示六个阶段：数据预处理、特征工程、模型训练、结果评估、自动优化、代码生成。

Round 日志展示 Round 类型、目标、训练模型、最佳模型、指标、是否达标、相对变化、是否晋升、Trial/时间、Agent 分析、调整动作、晋升理由以及继续/停止原因。原始 Action ID、JSON 和技术协议默认收纳在折叠的高级证据区域。

浏览器实测中，Baseline 卡片完整展示 17 Trial、0.2629 RMSE、已达到目标、晋升为 Current Best 和精确停止原因；最终输出区展示模型评估、报告、模型包/Python、C/C++ Preview 和部署验证入口。

## 9. 停止条件 V1 验证

| 条件 | 结果 |
|---|---|
| 达到目标立即停止 | 通过，真实浏览器与 Engine 验证 |
| 最多 3 轮包含 Baseline | 通过，真实 Engine 验证 |
| 总 Trial ≤ 100 | 通过，真实计数与预运行门禁验证 |
| 时间不足不启动下一轮 | 通过，使用真实墙钟时间 |
| 连续 2 轮无明显提升 | 通过，真实三轮 Engine 验证 |
| 无合法动作 | 通过，不创建虚假 Run |
| 连续失败 2 次 | 通过，既有集成测试保持通过 |
| 授权撤销/越权 | 通过 |
| Validator/Compiler | 通过，每个 Candidate Plan 必经校验和编译 |

## 10. 修改文件

后端：

- `backend/app/agent/service.py`
- `backend/tests/agent/test_service.py`
- `backend/tests/agent/test_real_engine_e2e.py`

前端：

- `frontend/src/components/agent/agentSetupDraft.ts`
- `frontend/src/components/agent/agentPresentation.ts`
- `frontend/src/components/run/AgentRunWorkspace.tsx`
- `frontend/src/pages/AgentExperimentPage.tsx`
- `frontend/tests/agentPresentation.test.ts`
- `frontend/tests/agentFirstProduct.test.ts`

文档：

- `docs/Review/Agent_First_Product_Refocus/AutoLab_Agent_Automation_Real_Acceptance_and_Strategy_Gap_Closure.md`

## 11. 自动化测试结果

2026-07-22 最终全量运行：

| 命令 | 结果 |
|---|---|
| `pytest tests -q` | 245 passed |
| `python -m compileall -q app tests` | 通过 |
| `npm test` | 94 passed |
| `npm run typecheck` | 通过 |
| `npm run build` | 通过，1645 modules transformed |

新增/强化覆盖：Baseline 达标、未达标进入 Round 2、最多三轮、100 Trial 门禁、真实 patience、无合法动作、quick→standard、添加模型、删除模型、旧目标协议晋升、Group 边界、锁定字段不变、精确中文停止原因和目标差距。

## 12. 前端人工验收手册

### A. Baseline 达标

1. 新建自动优化任务并上传回归 CSV。
2. 选择目标变量，设置一个容易达到的 RMSE 上限。
3. 确认标准配置 3 轮 / 100 Trial 并启动。
4. 验证只产生 Round 1 · Baseline。
5. 验证显示“基线实验已达到性能目标，无需继续优化。”和“距离目标：已达到”。

### B. 未达标多轮

1. 设置较严格但合理目标。
2. 验证 Round 1 未达标后出现 Round 2 · Optimization。
3. 对照两轮“训练模型”和“本轮消耗”，确认动作真实影响下一轮。
4. 检查 Agent 分析、调整动作、指标变化、晋升原因和下一步说明。

### C. 策略动作

1. quick→standard：确认动作名为“扩大搜索预算档位”，下一轮 Trial 增加。
2. 增加候选模型：确认下一轮训练模型列表增加。
3. 淘汰低价值模型：确认下一轮训练模型列表减少。
4. 展开高级证据核对 Executable Plan/日志，不应与默认中文摘要矛盾。

### D. 停止条件

分别验证最多三轮、Trial/时间不足、连续两轮无提升和无合法动作。每次终态都应有明确中文原因，且终止后刷新页面不会继续创建 Run。

### E. 安全与兼容

1. 对照每轮方案，确认 Target、Group、Metric、Validation 不变。
2. 从 AI 下一步建议创建 Candidate Draft，确认必须进入 Plan Preview 并由用户确认。
3. 从最终输出打开 Results / Experiment Detail / 报告 / 模型包 / 部署验证。
4. 从实验中心打开旧单次 Run 和旧 Agent Session，确认仍可查看。

## 最终判断

Agent 已真实完成有限动作集内的自动优化闭环，而非只展示多轮 UI。当前真实能力边界是“调整搜索预算档位与模型候选集合”；参数空间重写、动态 Trial 调度和 LLM 执行仍未实现，并已在产品说明中保持诚实。
