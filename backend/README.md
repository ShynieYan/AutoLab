# AutoLab Backend

P0 backend skeleton for AI Algorithm Lab. It exposes mock APIs for the frontend flow only.

## Start

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python -m uvicorn app.main:app --reload --port 8010
```

## P0 Scope

- Health check
- Mock dataset summary
- Mock planner preview
- Mock experiment run status
- Mock result summary

No real AutoML training, LLM calls, report generation, or Python project export is implemented in P0.
