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


app = FastAPI(
    title="AI Algorithm Lab API",
    version="0.1.0",
    description="AutoML Lab API for DatasetAnalyzer, RuleBasedPlanner, PlanCompiler, Run Service, and AutoML Engine MVP.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "ok", "phase": "P0.5-final-freeze"}


app.include_router(dataset_router, prefix="/api/datasets", tags=["datasets"])
app.include_router(planner_router, prefix="/api/planner", tags=["planner"])
app.include_router(plans_router, prefix="/api/plans", tags=["plans"])
app.include_router(run_router, prefix="/api/run", tags=["run"])
app.include_router(setup_router, prefix="/api/setup", tags=["setup"])
app.include_router(settings_router, prefix="/api/settings", tags=["settings"])
app.include_router(history_router, prefix="/api/experiments", tags=["experiment-history"])
app.include_router(agent_router, prefix="/api/agent", tags=["agent"])
