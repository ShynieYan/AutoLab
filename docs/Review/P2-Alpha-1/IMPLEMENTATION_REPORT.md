# AutoLab P2 Alpha-1 阶段报告

## 完成范围

- P2-A：LLM Provider 设置、连接测试、摘要白名单安全网关、不可用时规则回退、草稿型输出协议。
- P2-B：基于 Run、Confirmed Plan、Evaluation、Reproducibility、Lineage、Model Package 和 Deployment Validation 后端事实导出 HTML、Markdown、JSON。
- P2-D：严格从 Model Package Manifest 生成 Python 推理示例、C 接口草案和部署说明，并提供 ZIP 下载。
- 未实现 P2-C、P2-E，也未声明任何 Preview 为生产能力。

## 安全边界

API Key 只在后端设置文件保存，GET/POST 响应只返回 `api_key_configured`。统一网关删除原始数据、CSV、患者标识、文件内容、路径和密钥字段；LLM 仅返回 explanation/report/recommendation draft，拒绝 executable_plan、confirmed_plan、run_command、agent_action。任何失败均回退规则草稿，且 `executable=false`、`requires_human_confirmation=true`。

## 新增 API

- `GET/POST /api/settings/llm`
- `POST /api/settings/llm/test-connection`
- `POST /api/llm/summarize-experiment`
- `POST /api/llm/draft-report-section`
- `POST /api/llm/draft-recommendations`
- `POST /api/runs/{run_id}/reports`
- `GET /api/reports/{report_id}` 与 `/download`
- `POST /api/exports/{export_id}/code-preview`
- `GET /api/code-previews/{preview_id}` 与 `/download`

## 新增协议

- `LLMSettingsView` / `SafeDraftRequest` / `DraftResponse`
- `AlgorithmReportManifest V1`
- `DeploymentCodePreview V1`

## 导航变化

Experiment Detail 增加“实验报告”Tab，模型交付包页增加代码 Preview 操作区；工作区设置页增加 LLM 设置区。

## 已知限制

- API Key 为本地后端文件持久化，未接操作系统密钥链。
- LLM 兼容 OpenAI Chat Completions 与 Ollama chat 常见协议，不覆盖所有厂商私有字段。
- PDF 未实现。
- C 文件是不可执行的接口草案，不含推理运行时、MCU 工程或模型转换。
- Python 示例依赖模型包文件与兼容 Python 环境，仍须人工适配部署目录。

## 内部自审结论

共执行两轮内部审查。第一轮发现 P1 11 项、P2 3 项，均已修复；第二轮补充 URL 校验、资源 ID 防路径穿越、隐私模式强制开启和独立 Lineage 实体。最终 P0=0、P1=0。详细记录见 `INTERNAL_AUDIT.md`。

## P2-A 安全确认

- Provider 支持 Disabled / Rule-only、OpenAI Compatible、Ollama、DeepSeek / GLM Compatible。
- API Key 不在 View 协议中返回，错误信息会替换密钥，前端密码框保存后清空。
- 只允许 HTTP(S) Provider URL，禁止内嵌账号、查询参数、片段和非网络协议。
- 隐私模式由后端强制开启；摘要网关递归删除 raw、CSV、患者/受试者标识、文件内容、密钥和路径字段，并替换字符串中的本地路径。
- 输出协议固定 `explanation_draft`、`report_text_draft`、`recommendation_draft`，且 `executable=false`、`requires_human_confirmation=true`。
- 检测到 executable_plan、confirmed_plan、run_command、agent_action 时拒绝 LLM 输出并回退规则草稿。

## P2-B 能力确认

- HTML、Markdown、JSON 使用同一 `content_sections` 后端事实结构。
- 文件与 Manifest 均包含 report ID、Run ID、生成时间、格式、限制说明和 checksum。
- 旧实验缺失事实使用 `evidence_insufficient`，不会由前端或 LLM 补造。
- 报告生成前执行二次脱敏，不复制原始数据、患者标识或本地路径。
- LLM 未启用时使用规则报告；启用时只增加明确标注的文案草稿。

## P2-D 能力确认

- 仅接受合法 Model Package Export ID，不支持直接从 Run 生成。
- Python 示例固定使用 Manifest 的 feature schema/order/label mapping，并明确要求放入可信模型包目录。
- C 草案包含 feature struct、Manifest 标签枚举、错误码和 predict 接口；不包含生产推理实现。
- 页面展示 Preview ID、文件、大小、SHA-256、warnings、limitations 和 ZIP 下载。
- Report 与 Code Preview 分别进入 `report`、`code_preview` Lineage 实体。

## P1.7 回归确认

全量后端测试覆盖 Experiment Detail、History、Results、复现、模型交付、部署验证和 Agent Session；前端测试覆盖详情导航、结果入口、复现操作、交付禁用原因及历史兼容。P2 未修改 Validator、Compiler、模型目录或搜索空间。

## 主要修改文件

- `backend/app/llm/schemas.py`、`service.py`
- `backend/app/delivery/report_service.py`、`code_preview_service.py`、`schemas.py`
- `backend/app/api/routes_llm.py`、`routes_reports.py`、`routes_code_previews.py`
- `backend/app/main.py`、`backend/app/core/config.py`
- `frontend/src/api/client.ts`、`types/p0.ts`
- `frontend/src/pages/SettingsPage.tsx`、`ExperimentDetailPage.tsx`
- `frontend/src/components/ChatSidebar.tsx`
- `backend/tests/test_p2_alpha1.py`、`frontend/tests/p2Alpha1Api.test.ts`

## 浏览器自动化记录

第一轮真实浏览器 UAT 已验证设置入口、规则回退反馈、HTML/Markdown/JSON 生成、报告结果卡、旧实验兼容和无模型包 Preview 限制。第二轮刷新详情页时被浏览器 URL 安全策略阻止，未尝试绕过；后续以专项 UI/API 测试和全量回归补足。
