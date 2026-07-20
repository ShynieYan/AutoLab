# AI Algorithm Lab

Agentic AutoML algorithm validation platform for algorithm engineers.

Current implementation phase: P0 frontend/backend skeleton for the Feature Table AutoML MVP.

## P0 Scope

- Frontend app shell and left navigation
- Home page with Feature Table and Time Series entries
- Time Series placeholder page
- Feature Table experiment creation UI
- Agent Plan preview UI
- Experiment run UI with mock polling
- Result page skeleton with mock ranking
- Settings placeholder page
- Backend FastAPI mock APIs

P0 intentionally does not implement real AutoML training, LLM integration, HTML report generation, final model export, or Python project export.

## 项目文档结构

项目文档统一放在 `docs/` 下，按职责拆分为四类：

- `docs/PRD/`：产品需求文档，记录 AutoML Lab 的产品定位、阶段目标、P0/P1 范围和业务流程。
- `docs/UI/`：UI/UX 规范，记录页面布局、视觉风格、Sidebar、页面模板、颜色与交互约束。
- `docs/Architecture/`：系统架构文档，后续补充前后端边界、模块职责、数据流和部署结构。
- `docs/Design/`：设计系统文档，P0 完成后升级，用于沉淀组件规范、设计 token 和可复用模式。

## Backend

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python -m uvicorn app.main:app --reload --port 8010
```

Health check:

```text
http://localhost:8010/health
```

## Frontend

```bash
cd frontend
npm install
npm run dev
```

Open:

```text
http://localhost:5173
```

## P0 Verification Flow

1. Open the frontend.
2. Click `Feature Table`.
3. Upload any `.csv`, `.xlsx`, `.xls`, or `.mat` file. P0 returns a mock dataset summary.
4. Confirm `target`, `group`, metric, validation, and budget fields.
5. Click `让 Agent 分析数据并生成实验计划`.
6. Review the mock Agent Plan and YAML preview.
7. Click `确认并开始实验`.
8. Wait for mock polling to complete.
9. Open `实验结果`.
10. Open `Settings` and click `测试连接`; it should show a P0 placeholder response.
# Windows 启动

推荐直接运行 Python 启动器：

```powershell
python .\run_autolab.py
```

启动器会自动使用 `backend/.venv` 中的项目环境。`run_autolab.cmd` 仅作为需要保留错误窗口时的备用诊断入口。
