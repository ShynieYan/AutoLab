from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes_dataset import router as dataset_router
from app.api.routes_planner import router as planner_router
from app.api.routes_plans import router as plans_router
from app.api.routes_run import router as run_router
from app.api.routes_setup import router as setup_router
from app.api.routes_history import router as history_router
from app.api.routes_agent import router as agent_router
from app.api.routes_settings import router as settings_router
from app.api.routes_workspace import router as workspace_router
from app.api.routes_exports import router as exports_router
from app.api.routes_intelligence import router as intelligence_router
from app.api.routes_llm import settings_router as llm_settings_router, llm_router
from app.api.routes_reports import router as reports_router
from app.api.routes_code_previews import router as code_previews_router
from app.api.routes_advisor import router as advisor_router


app = FastAPI(
    title="AI Algorithm Lab API",
    version="0.1.0",
    description="AutoLab local experiment validation and deployment-readiness API.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health_check() -> dict[str, object]:
    return {
        "status": "ok",
        "phase": "P1.7",
        "capabilities": {
            "validation_strategies": [
                "k_fold",
                "stratified_k_fold",
                "group_k_fold",
                "leave_one_group_out",
            ],
        },
    }


app.include_router(dataset_router, prefix="/api/datasets", tags=["datasets"])
app.include_router(planner_router, prefix="/api/planner", tags=["planner"])
app.include_router(plans_router, prefix="/api/plans", tags=["plans"])
app.include_router(run_router, prefix="/api/run", tags=["run"])
app.include_router(setup_router, prefix="/api/setup", tags=["setup"])
app.include_router(settings_router, prefix="/api/settings", tags=["settings"])
app.include_router(history_router, prefix="/api/experiments", tags=["experiment-history"])
app.include_router(agent_router, prefix="/api/agent", tags=["agent"])
app.include_router(workspace_router, prefix="/api/workspace", tags=["workspace"])
app.include_router(exports_router, prefix="/api", tags=["model-delivery"])
app.include_router(intelligence_router, prefix="/api", tags=["experiment-intelligence"])
app.include_router(llm_settings_router, prefix="/api/settings", tags=["llm-settings"])
app.include_router(llm_router, prefix="/api/llm", tags=["llm-drafts"])
app.include_router(reports_router, prefix="/api", tags=["algorithm-reports"])
app.include_router(code_previews_router, prefix="/api", tags=["deployment-code-preview"])
app.include_router(advisor_router, prefix="/api/experiments", tags=["experiment-advisor"])
