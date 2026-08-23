# AutoLab Phase D 遗留入口与兼容代码清查（Phase E 已处置）

## 结论

Phase E 已根据生产引用、内部导航、测试合同和历史深链完成前端孤立代码清理。后端能力、协议与可恢复主链未改变。

## Phase E 处置结果

| 候选 | 核查结果 | Phase E 处置 | 保留边界 |
| --- | --- | --- | --- |
| `AgentExperimentPage` | 无 App 路由、导入或测试调用 | 已删除 | Agent Run 继续使用 `AgentRunWorkspace` |
| 时间序列与数据集库占位页 | 只有不可达 `PageKey` 与 App switch | 页面、导入、switch 与 PageKey 已删除 | 未新增替代路由，现有 URL 解析不变 |
| `ControlModeSelector` | 无生产组件引用 | 已删除 | 控制模式协议值与现有设置流程不变 |
| `startRun(plan)` 客户端适配器 | 无前端调用，主链使用 `startConfirmedPlanRun` | 已删除 | 后端 `/api/run/start` 与确认方案启动保持不变 |
| Advisor/Proposal 孤立展示 | 无生产页面引用；旧详情入口已隐藏 | 独立组件、未渲染面板与孤立样式已删除 | Suggestion/Intelligence API、类型、审计读取和后端能力保留 |

## 保留边界

- `ai_auto`、`hybrid`、`expert` 是持久化协议值，不做迁移；界面统一使用产品化名称。
- Deployment Code Preview 是安全能力边界，继续保留 Preview 标识和非生产说明。
- `/health.phase = P1.7` 暂作为兼容字段保留；未来修改需单独设计 API 版本迁移。
- Agent、Lineage、报告、模型包、部署验证、Advisor、Suggestion 和 Workspace 后端能力均不属于本轮删除范围。

## 后续迁移项

- `/health.phase = P1.7` 只可在单独的 API 版本迁移中调整响应字段或取值。
- 如未来恢复 Advisor/Intelligence 产品入口，应基于当前四区详情与 Results 四 Tab 重新设计，不恢复已删除的孤立展示实现。
