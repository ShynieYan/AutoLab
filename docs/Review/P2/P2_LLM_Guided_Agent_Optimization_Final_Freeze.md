# P2 LLM-Guided Agent Optimization Final Freeze

## 1. 冻结范围、分支与基点

- 冻结分支：`p2-llm-proposal`
- 基点：`67184d1d0762ed29625a415cf473cb692443a00c`
- 基点标签：`v2-p1.9-run-records-audit`
- 冻结目标：在不改变 Agent V2 规则模式、训练算法和后端协议边界的前提下，冻结规则自动优化与 DeepSeek 辅助自动优化的安全集成、审计语义和前端可信度修复。

## 2. 两套 Agent 模式

### 规则自动优化

规则模式继续由既有 Agent V2 规则链路生成候选动作，不调用 LLM。候选动作仍受原有权限、Validator、Compiler、预算和运行授权约束。

### DeepSeek 辅助自动优化

DeepSeek 模式只为既有安全规则候选提供结构化 Proposal。Proposal 本身不可执行；只有与本轮规则安全候选保守匹配，并依次通过 Policy Gate、权限、Validator、Compiler 和预算检查的 Delta，才可由 Agent 自动采纳。任一环节失败均回退规则链路。

## 3. 设置页变化

设置页分别呈现用户选择模式、Provider 连接状态、当前实际生效模式和规则回退状态。顶部只显示一个“当前实际生效”结果。隐私边界说明始终展示；只有未配置、连接不可用、实际回退或 DeepSeek 无法生效时才展示回退警告。连接可用且实际生效为 DeepSeek 时，不再显示“LLM 不可用，已回退规则模式”。

## 4. DeepSeek 辅助自动优化流程

1. Agent 生成本轮规则安全候选。
2. 后端构造只含结构化、脱敏摘要的 LLM 输入。
3. Provider 返回结构化 LLM Proposal。
4. Proposal 经过协议解析和 Policy Gate。
5. Delta 被标准化，并与规则安全候选做保守匹配。
6. 匹配项继续经过权限、Validator、Compiler 和预算检查。
7. 每轮最多采纳一个 LLM 辅助动作；每个 Session 最多采纳两个。
8. 采纳结果或未采纳原因进入 Run 与运行记录审计证据。
9. 无合法匹配、Provider 异常或任何安全检查失败时，继续使用规则 Agent。

## 5. LLM 输入安全摘要

输入只包含数据规模与字段类型摘要、实验结论摘要、模型评估摘要、Agent 优化摘要、交付摘要、部署约束摘要、运行记录摘要和关键限制等后端生成信息。摘要有长度和集合数量限制，不包含原始 CSV 行、文件内容、模型二进制或完整运行日志。

## 6. 敏感信息过滤

安全载荷会过滤 API Key、Secret、Token、Raw、CSV、文件内容、workspace 文件、患者/受试者标识、医疗记录以及以路径结尾的字段。Provider 错误信息会清除已配置密钥。LLM 输出若命中不安全内容规则会被拒绝，不进入执行链路。

## 7. Policy Gate 规则

`proposal-policy-v1` 检查以下边界：

- 禁止修改 Target、Group、Metric、Validation；
- 禁止修改原始标签或原始数据；
- 禁止绕过 Validator、Compiler 或 Group validation；
- 禁止增加总预算；
- 禁止直接启动 Run；
- 禁止创建 Agent Action 或修改 Confirmed Plan；
- 禁止使用未注册模型；
- 禁止读取、上传或外发原始数据和敏感信息；
- 禁止自动部署。

## 8. 自动采纳规则

自动采纳不是“执行 LLM 指令”。只有 Policy Gate 通过、Delta 字段与动作类型在允许集合内、有证据引用、预算不增加、与本轮规则安全候选一致，并通过既有执行能力检查的 Proposal Delta 才可采纳。采纳后记录 Proposal、Delta、校验结果和最终决策来源。

## 9. 禁止动作规则

LLM 不得直接创建 Agent Action、启动 Run、修改 Confirmed Plan、扩张总预算、改变 Target / Group / Metric / Validation、操作原始数据、绕过校验、使用未注册模型或自动部署。被禁止的建议只能作为拒绝证据记录，不得进入执行链路。

## 10. 回退规则

以下情况安全回退规则 Agent：LLM 未配置、连接不可用、调用失败、调用超时、返回非法 JSON、Proposal 协议不合法、Policy Gate 拒绝、没有可采纳 Delta、未匹配规则安全候选，或后续权限/Validator/Compiler/预算检查失败。规则模式本身不调用 LLM。

## 11. `fallback_reason` 分类

- `llm_not_configured`：LLM 未配置；
- `llm_unavailable`：Provider 不可用；
- `llm_call_failed`：调用失败；
- `llm_timeout`：调用超时；
- `llm_invalid_json`：返回格式异常；
- `llm_schema_invalid`：JSON 存在但 Proposal 不符合协议；
- `policy_rejected`：未通过安全检查；
- `no_adoptable_delta`：通过安全检查但无 Agent 可采纳动作；
- `no_matching_safe_candidate`：未匹配本轮规则安全候选；
- `conservative_rule_fallback`：已生成 Proposal，但按保守策略使用规则候选。

未生成有效 Proposal 时，不再错误表述为“有效 Proposal 未被采纳”。

## 12. Run 页面展示

Run 页面保留 DeepSeek 过程证据：是否调用、是否生成 Proposal、Policy Gate 状态、是否采纳、未采纳或回退原因、最终决策来源。普通视图使用中文状态文案，高级证据保留结构化枚举供工程审计。规则模式明确为不调用 DeepSeek。

## 13. Results / 运行记录与审计展示

运行记录与审计记录优化模式、Provider/模型、Proposal 标识、输入摘要哈希、Policy Gate、接受/拒绝 Delta、采纳状态、回退原因和事件证据。完整度由同一模型生成总状态、缺失项、摘要和下一步，并分别判断运行记录、方案证据、Agent 记录与交付记录；Confirmed Plan 或字段锁定来源缺失时不得标记为完整。

## 14. AI 解读类入口收敛

前台 AI 结果解读、AI 下一步建议和手动生成 LLM 优化建议主入口继续隐藏。本阶段不恢复智能结论，也不将运行记录包装成 AI 解读页。

## 15. 保留的 DeepSeek 审计证据

保留调用状态、Provider 与模型标识、Proposal ID、输入摘要哈希、Token 使用摘要、Policy Gate 结果、Delta 接受/拒绝结果、采纳状态、未采纳原因、回退原因和最终决策来源。原始数据、密钥、本地绝对路径和完整日志不进入交付型审计导出。

## 16. 受控 LLM 自动采纳验收

受控 Mock Provider 覆盖了完整成功链路：固定安全 Proposal 通过 Policy Gate，与规则安全候选匹配，通过权限、Validator、Compiler 和预算检查后被 Agent 自动采纳。测试同时验证每轮/Session 采纳上限及未匹配时的保守回退语义。

## 17. 真实 DeepSeek 回归结果

本地真实 Provider 回归已验证 DeepSeek 调用与 Proposal 审计落盘路径；回归中观察到第三方输出存在非法 JSON 情况，系统将其分类为 `llm_invalid_json` 并安全回退，未把无效内容送入 Agent 执行链路。由于真实模型输出不可完全稳定，完整自动采纳成功链路以受控 Mock Provider 作为可重复验收依据。本地回归产物属于临时 Proposal/UAT 数据，未纳入冻结提交。

## 18. 设置页实际生效模式修复

实际生效模式不再由单一布尔值推断。展示模型明确区分用户选择模式、Provider 连接状态、实际生效模式和是否发生规则回退；页面顶部因此不会同时出现互相冲突的可用与回退结论。

## 19. 运行记录完整度修复

完整度结论统一由同一个计算结果生成。缺少 Confirmed Plan、字段来源或锁定信息时，总状态不能为“完整”；非完整状态不会显示“关键运行证据均已记录”。缺失项和下一步说明与总状态保持一致。

## 20. Results Tab ARIA 语义

Results 四个 Tab 保持现有结构，补齐 `role="tablist"`、`role="tab"`、`aria-selected`、`aria-controls` 和 `role="tabpanel"`，不改变入口、内容结构或交互功能。

## 21. 自动化测试结果

- Backend：`pytest tests -q`，314 passed；
- Backend：`python -m compileall -q app tests`，通过；
- Frontend：`npm test`，150 passed；
- Frontend：`npm run typecheck`，通过；
- Frontend：`npm run build`，通过；
- Git：`git diff --check`，通过（仅 Git 行尾转换提示，无空白错误）。

## 22. 已知限制

- 第三方模型可能返回非法 JSON，但系统会记录为 `llm_invalid_json` 并安全回退；
- 真实 DeepSeek 输出不可完全稳定，因此自动采纳完整链路主要由受控 Mock Provider 验证；
- DeepSeek 只能使用安全摘要，不能读取原始数据；
- DeepSeek 不能直接创建 Agent Action 或启动 Run；
- 前台 AI 结果解读 / AI 下一步建议已隐藏；
- 模型评估密度、Run 页面层级、实验中心辨识效率和 CSS 累积问题留到冻结后的前端体验优化阶段；
- 本阶段不包含设备实测、生产级 C/C++、ONNX/TFLite、时间序列或论文理解；
- Results 与 Experiment Detail 仍保持现有独立结构。

## 23. 后续建议

冻结后单独启动前端体验优化任务，优先处理模型评估信息密度、Run 页面层级和实验中心辨识效率，再规划 CSS 渐进式收敛。上述工作不应改变本次冻结的 Agent、训练、API、安全门禁和审计语义。真实 Provider 回归宜继续作为非阻断观测项，并保留受控 Mock Provider 作为自动采纳链路的确定性回归基线。
