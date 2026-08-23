# AutoLab Phase D 遗留入口与兼容代码清查

## 结论

Phase D 仅完成产品命名和版本表达收口，不删除路由、客户端适配器或后端能力。以下候选均需在核心主链再次冻结并确认无外部深链后，才能进入 Phase E 删除。

## Phase E 候选

| 候选 | 当前调用证据 | Phase D 处置 | Phase E 前置检查 |
| --- | --- | --- | --- |
| `AgentExperimentPage` | App 无导入和路由；现主链使用 `AgentRunWorkspace` | 保留文件 | 检查外部文档、测试和历史深链 |
| 时间序列占位页 | 仅由内部 `PageKey` 和 App switch 引用，无可见入口 | 保留兼容路由 | 确认无外部调用后连同 PageKey 清理 |
| 数据集库占位页 | 仅由内部 `PageKey` 和 App switch 引用，无可见入口 | 保留兼容路由 | 确认无外部调用后连同 PageKey 清理 |
| `ControlModeSelector` | 无生产组件引用，测试只验证主流程未使用 | 保留文件 | 检查历史草稿和插件引用 |
| `startRun(plan)` 客户端适配器 | 前端无调用；主链使用 `startConfirmedPlanRun` | 保留接口 | 确认无第三方调用和旧构建依赖 |
| `OptimizationAdvisorCard` | 无生产页面引用 | 保留组件与规则类型 | 保留后端 Optimization 能力，仅评估删除孤立展示组件 |
| `LLMOptimizationProposalCard` | 无生产页面引用；Suggestion 仍用于 Results 审计证据 | 保留组件、API 和类型 | 不得删除 Suggestion 历史读取和审计链 |

## 保留边界

- `ai_auto`、`hybrid`、`expert` 是持久化协议值，不做迁移；界面统一使用产品化名称。
- Deployment Code Preview 是安全能力边界，继续保留 Preview 标识和非生产说明。
- `/health.phase = P1.7` 暂作为兼容字段保留；未来修改需单独设计 API 版本迁移。
- Agent、Lineage、报告、模型包、部署验证、Advisor、Suggestion 和 Workspace 后端能力均不属于本轮删除范围。
