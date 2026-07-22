# P2 Alpha-1 前端人工验收手册

## LLM 设置

1. 从左侧“智能能力”点击“LLM 设置 · Alpha”，确认能进入工作区设置的安全接入区。
2. 选择 Disabled / Rule-only，保存后确认显示“规则模式”。
3. 选择 OpenAI Compatible、Ollama 或 DeepSeek / GLM Compatible，填写服务地址、模型、API Key 并保存；确认密码框清空，只显示“已安全配置”。
4. 点击“测试已保存配置”。可用服务应显示“连接测试成功”；不可用服务应显示“连接不可用，已回退规则模式”，并给出可理解的排查提示。
5. 检查页面隐私说明：不发送原始 CSV、患者标识、工作区文件、路径或 API Key；不能修改 Target、Group、Confirmed Plan，不能启动 Run、Agent 或绕过 Validator/Compiler。

## 报告导出

6. 禁用 LLM，打开任一 Experiment Detail→“实验报告”，确认 LLM 选项禁用且提示“规则报告模式”。
7. 依次生成 HTML、Markdown、JSON；每次确认 loading 文案、报告 ID、中文格式、生成方式、时间、大小、限制说明和下载按钮。
8. 下载三种文件，确认均包含相同章节、report ID 和 Alpha/临床/监管/设备限制；JSON 必须是结构化 `content_sections`。
9. 对 P1.6/旧实验导出报告，确认缺失事实显示 `evidence_insufficient`，不伪造证据。
10. 配置并成功连接 LLM 后，勾选“使用 LLM 文案草稿”生成报告；确认结果卡标记“包含 LLM 草稿（需人工确认）”，且事实章节保持不变。

## 部署代码 Preview

11. 打开没有 Model Package 的旧实验→“模型交付包”，确认显示“请先创建模型交付包，再生成部署代码 Preview”，生成按钮不可见。
12. 对具备最终模型 Artifact 的实验创建模型交付包，确认交付包状态、Manifest 与加载校验正常。
13. 分别点击“生成 Python 推理示例”“生成 C 接口草案”“生成全部并打包 ZIP”；失败时检查错误及重试建议。
14. 成功后检查 Preview ID、目标内容、文件数量、每个 SHA-256、warnings、limitations 和 ZIP 下载入口。
15. 下载 ZIP，检查 Python 示例的特征名/顺序/标签映射与 Model Package 一致；检查 C 草案包含 feature struct、label enum、error code、predict interface。
16. 检查 ZIP 中所有文件均有 Preview 标识，且明确未经过目标设备编译、设备性能、RAM/延迟或数值一致性验证，不代表生产可用或设备部署完成。

## P1.7 主链回归

17. 新建结构化表格实验并完成 Run；打开 Results 和 Experiment Detail。
18. 检查复现证据、运行复现预检并创建复现草案。
19. 检查模型交付包创建和部署验证页面；主机 benchmark 不得显示为设备实测。
20. 检查 History 的查看详情/查看结果、左侧实验中心、最近实验和 Agent Session 均可正常进入。
