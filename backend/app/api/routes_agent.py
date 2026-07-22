from fastapi import APIRouter, HTTPException, Query
from typing import Optional

from app.agent.schemas import AgentDryRunResponse, AgentSession, AgentSessionCreateRequest, AgentSessionDetail
from app.agent.service import AgentServiceError, default_agent_service
from app.agent.store import default_session_store


router = APIRouter()


def handle(call):
    try: return call()
    except AgentServiceError as exc: raise HTTPException(status_code=exc.status_code, detail={"code": exc.code, "message": str(exc)}) from exc


@router.get("/sessions", response_model=list[AgentSession])
def list_sessions(
    confirmed_plan_id: str = Query(..., min_length=1),
    status: Optional[str] = None,
):
    return default_session_store.list_plan(confirmed_plan_id, status)


@router.post("/sessions", response_model=AgentSession)
def create_session(request: AgentSessionCreateRequest): return handle(lambda: default_agent_service.create_session(request))
@router.post("/sessions/{session_id}/authorize", response_model=AgentSession)
def authorize_session(session_id: str): return handle(lambda: default_agent_service.transition(session_id, "authorized"))
@router.post("/sessions/{session_id}/pause", response_model=AgentSession)
def pause_session(session_id: str): return handle(lambda: default_agent_service.transition(session_id, "paused"))
@router.post("/sessions/{session_id}/resume", response_model=AgentSession)
def resume_session(session_id: str): return handle(lambda: default_agent_service.transition(session_id, "running"))
@router.post("/sessions/{session_id}/cancel", response_model=AgentSession)
def cancel_session(session_id: str): return handle(lambda: default_agent_service.transition(session_id, "cancelled"))
@router.post("/sessions/{session_id}/revoke", response_model=AgentSession)
def revoke_session(session_id: str): return handle(lambda: default_agent_service.revoke(session_id))
@router.post("/sessions/{session_id}/dry-run", response_model=AgentDryRunResponse)
def dry_run(session_id: str): return handle(lambda: default_agent_service.dry_run(session_id))
@router.post("/sessions/{session_id}/run-round", response_model=AgentSessionDetail)
def run_round(session_id: str): return handle(lambda: default_agent_service.run_single_round(session_id))
@router.post("/sessions/{session_id}/run", response_model=AgentSessionDetail)
def run_session(session_id: str): return handle(lambda: default_agent_service.run_multi_round(session_id))
@router.get("/sessions/{session_id}", response_model=AgentSessionDetail)
def get_session(session_id: str): return handle(lambda: default_agent_service.detail(session_id))
