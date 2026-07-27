from fastapi import APIRouter, HTTPException

from app.advisor.schemas import CandidateDraftRequest, CandidateDraftResponse, LLMExperimentSuggestion, SuggestionRequest
from app.advisor.service import SuggestionError, default_advisor_service

router = APIRouter()

def invoke(fn):
    try: return fn()
    except SuggestionError as exc:
        raise HTTPException(status_code=exc.status_code, detail={"code": exc.code, "message": str(exc)}) from exc

@router.post("/{run_id}/suggestions", response_model=LLMExperimentSuggestion)
def generate_suggestion(run_id: str, request: SuggestionRequest): return invoke(lambda: default_advisor_service.generate(run_id, request))

@router.get("/{run_id}/suggestions", response_model=list[LLMExperimentSuggestion])
def list_suggestions(run_id: str): return default_advisor_service.list_for_run(run_id)

@router.get("/suggestions/{suggestion_id}", response_model=LLMExperimentSuggestion)
def get_suggestion(suggestion_id: str): return invoke(lambda: default_advisor_service.get(suggestion_id))

@router.post("/suggestions/{suggestion_id}/candidate-draft", response_model=CandidateDraftResponse)
def candidate_draft(suggestion_id: str, request: CandidateDraftRequest):
    if request.confirmed_by_user is not True:
        raise HTTPException(status_code=422, detail={"code": "USER_CONFIRMATION_REQUIRED", "message": "用户必须明确确认后才能创建候选草案。"})
    return invoke(lambda: default_advisor_service.create_candidate(suggestion_id, request))

@router.post("/suggestions/{suggestion_id}/abandon", response_model=LLMExperimentSuggestion)
def abandon_suggestion(suggestion_id: str): return invoke(lambda: default_advisor_service.abandon(suggestion_id))
