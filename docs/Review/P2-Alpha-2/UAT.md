# AutoLab P2 Alpha-2 — LLM Assisted Experiment Advisor

## 闭环与安全边界

固定流程：Experiment facts → 安全摘要网关 → 结构化 Suggestion V1 → Suggestion Validator → Candidate Draft → Existing Constraint Validator → Plan Validator → Compiler Capability Check → Plan Preview → 用户确认。

Suggestion 和 Candidate Draft 均标记为 `executable: false`。服务不提供从建议启动 Run、写入 Agent Session、创建 Agent Action、自动确认或自动部署的接口。Target、Group、原始标签、原始数据和锁定字段不得由建议覆盖。

LLM 输入仅包含后端生成的 dataset、experiment、results、failed models、compile feedback、reproducibility 和用户目标摘要；敏感键、本地路径、API Key、原始样本与工作区文件内容会在请求前裁剪或脱敏。

## 浏览器人工验收

1. 启动后端和前端，进入一个带 Confirmed Plan 的已完成实验详情，打开“AI 下一步建议”。
2. DeepSeek 已配置且连接测试成功时，填写实验目标，点击“使用 LLM 生成”；确认显示结构化观察、证据引用、风险、建议修改、成本/限制和禁止项检测。
3. 暂停或禁用 LLM，刷新页面；确认 LLM 按钮禁用并显示“请先配置 LLM 设置”，规则生成仍可使用。
4. 点击“使用规则生成”；确认建议可生成且标记为不可执行草稿。
5. 下载建议 JSON，确认协议为 `1.0`，无原始 CSV 行、本地绝对路径、API Key 或患者标识。
6. 勾选合法建议并创建实验草稿；确认页面进入实验设计/Plan Preview，显示原方案、修改点、原因、证据、风险与重新授权提示。
7. 在确认方案前检查运行入口；确认不能启动 Run，也没有 Agent 自动启动记录。
8. 使用 API 提交 Target、Group 或锁定 Metric 的 override；确认返回 422 和结构化拒绝原因，且没有生成 Candidate Draft。
9. 模拟 DeepSeek 请求失败后再次生成；确认显示 fallback 原因并返回规则建议，错误不会被吞掉。
10. 导出实验报告；确认报告中的建议带有“未经人工确认，不代表已执行”标记，并区分建议状态、是否转草稿与后续 Run。
11. 放弃一条建议；确认状态变为 `abandoned`，创建草稿按钮禁用。
12. 检查 Agent 页面和运行审计；确认 Suggestion 不会创建 Agent Session/Action 或绕过预算闸门。

## 已知限制

- Alpha-2 是单轮建议与人工确认闭环，不是 LLM Agent 或多轮自动优化。
- LLM 输出质量取决于 Provider；不合规 JSON 会回退规则建议。
- 非方案动作（模型包、部署验证、数据风险复核）只作为后续人工任务建议，不会自动执行。
- 报告可记录建议状态，但不会推断建议与后续 Run 的因果关系。

## 2026-07-21 真机验收记录

- Provider：DeepSeek（`deepseek_glm`），模型：`deepseek-v4-flash`；连接测试为 `available`。
- 分类与失败模型样本：`run-b080eaa87c90`；真实 LLM 请求、协议失败 fallback、合法 Candidate Draft 均已验证。
- 回归 + Expert + 多锁字段样本：`run-04a00857cf8b`；真实中文建议与锁定验证策略拒绝已验证。
- P1.6 历史样本：`run-0023888d973c`；允许查看只读建议，禁止创建草稿。
- Candidate Draft 已直达 Plan Preview；用户确认前 Run 与 Results 步骤均为禁用。
- Target、Group、Features、Confirmed Plan 和锁定 Search Budget/Validation 的覆盖请求均返回 422。
- 连接失败时页面进入规则模式、禁用 LLM 按钮并保留规则生成入口；恢复配置后连接重新变为 available。
- JSON 报告包含“LLM 生成建议草稿，未经人工确认，不代表已执行。”以及 converted/draft 状态。
- 安全摘要检查未包含 API Key、本地路径、数据预览行或 patient_id。
