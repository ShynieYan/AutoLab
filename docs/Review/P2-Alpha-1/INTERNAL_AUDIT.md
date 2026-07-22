# P2 Alpha-1 内部自审记录

## 分级标准

- P0：能力无法触发或阻断主链。
- P1：能力可触发，但状态、安全、错误或用户闭环不完整。
- P2：不影响能力完成的文案与交互优化。
- P3：超出 Alpha-1 必要范围的后续增强。

## 第一轮：静态审查与真实用户路径

### P0

无。

### P1

1. 报告文件内容缺少自身 `report_id`，只在 Manifest 中存在。
2. LLM 摘要网关只拒绝少量精确字段名，变体字段与嵌入文本的本地路径可能漏过。
3. LLM 不可用回退规则草稿时，报告 Manifest 仍可能标为 `llm_draft`。
4. 报告数据摘要错误读取 `row_count`，而历史 ExperimentPlan 实际字段为 `rows`。
5. 报告事实缺少统一二次脱敏，历史错误字符串可能夹带本地路径。
6. C 标签枚举按字典顺序编号，没有严格使用 Manifest 的 `encoded -> original` 映射。
7. Python Preview 没有明确说明 ZIP 不包含模型文件以及如何放置到 Model Package。
8. Preview 成功卡只显示文件名，缺少 checksum、warnings、limitations。
9. LLM 当前模式、连接状态和报告格式直接暴露英文内部值。
10. 浏览器首次 UAT 发现连接失败详情显示英文。
11. 左侧导航没有明确的 LLM Alpha 和部署代码 Preview 分组。

以上全部修复。

### P2

1. 报告与 Preview 的生成按钮、成功标题和下一步动作进一步中文化。
2. 隐私说明补充禁止修改 Target、Group、Confirmed Plan、启动 Run、Agent Action 和绕过 Validator/Compiler。
3. 报告 limitations 改为中文，并明确 Alpha、临床、监管和设备实测边界。

以上全部修复。

### P3

1. API Key 后续可接操作系统密钥链；Alpha-1 仍为本地后端文件保存。
2. 持久化报告/Preview 历史列表已在后续收尾完成；删除与保留策略仍作为非阻断增强。
3. 后续可扩展更多厂商私有鉴权字段，不在本阶段扩展。

## 第二轮：修复后安全与审计复审

新增检查项：Provider URL 仅允许无内嵌账号和查询参数的 HTTP(S)；Report/Preview ID 不能路径穿越；报告和代码 Preview 使用独立 Lineage 实体及关系；隐私模式后端强制开启。

第二轮 P0：0。第二轮 P1：0。

## 浏览器 UAT 记录

- 已真实进入 LLM 设置页，验证 Provider 列表、隐私说明、规则模式和连接失败回退反馈。
- 已真实进入历史 Experiment Detail，验证 Results、实验报告入口和旧实验兼容。
- 已在规则模式生成 HTML、Markdown、JSON，验证 loading、成功结果卡、中文格式、限制说明和下载入口。
- 已验证无 Model Package 时不展示生成按钮，并显示“请先创建模型交付包，再生成部署代码 Preview”。
- 第二轮刷新本地详情页时被浏览器 URL 安全策略阻止；未绕过。后续修复由前端专项测试、后端专项测试及全量回归覆盖。

## 最终测试

- Backend：`230 passed`。
- Backend compileall：通过。
- Frontend：`89 passed`。
- Frontend typecheck：通过。
- Frontend production build：通过。

最终退出条件：P0=0、P1=0，满足进入前端人工验收的条件。
