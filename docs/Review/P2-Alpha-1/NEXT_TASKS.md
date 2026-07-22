# AutoLab 后续任务清单

## 已在本轮完成的 Alpha-1 收尾

- 报告历史持久化列表与页面刷新恢复。
- 部署代码 Preview 历史列表与页面刷新恢复。
- Settings、报告、Preview 运行时目录加入 Git 忽略，防止 API Key 和生成物误提交。
- 旧 P0 连接测试接口明确停用并指向新 LLM 接口。
- README 更新为 P2 Alpha-1 的真实能力和安全边界。

## 下一阶段推荐：P2 Alpha-2（需单独确认范围）

1. LLM 建议接入受控实验设计界面：只生成候选建议，不直接写 Confirmed Plan。
2. 建议必须转换为结构化 Proposal，并经过现有 Validator、Compiler 和用户确认。
3. 将 Evaluation、Reproducibility、Deployment Summary 反馈给 LLM，生成下一轮优化建议草稿。
4. 为每次 LLM 请求保存脱敏字段清单、Provider、模型、Prompt 版本、响应来源和 fallback 状态。
5. 增加 token/调用次数预算与超限回退，但不引入异步队列。

## 明确延期

- P2-C 时间序列实验：需要独立的数据协议、切分、窗口和指标设计。
- P2-E 算法文章理解：需要文档解析、引用追踪和复现实验隔离设计。
- LLM Agent 自动执行、多轮无人值守优化：需更高等级授权、审计、成本和停止条件评审。
- PDF/监管模板、临床有效性结论、真实设备验证、生产级 C/C++、ONNX/TFLite 转换。
- 异步任务队列、新模型和新搜索空间。

## 非阻断工程增强

- API Key 接入操作系统密钥链。
- 增加报告/Preview 删除与保留策略，但必须沿用 Workspace 安全清理预览。
- 扩展厂商私有鉴权和模型发现协议。
