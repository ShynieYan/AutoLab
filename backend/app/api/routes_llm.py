from fastapi import APIRouter
from app.llm.schemas import DraftResponse, LLMSettingsInput, LLMSettingsView, SafeDraftRequest
from app.llm.service import default_llm_service

settings_router=APIRouter()
llm_router=APIRouter()
@settings_router.get("/llm",response_model=LLMSettingsView)
def get_llm_settings(): return default_llm_service.view()
@settings_router.post("/llm",response_model=LLMSettingsView)
def save_llm_settings(value: LLMSettingsInput): return default_llm_service.save(value)
@settings_router.post("/llm/test-connection",response_model=LLMSettingsView)
def test_llm_connection(): return default_llm_service.test_connection()
@llm_router.post("/summarize-experiment",response_model=DraftResponse)
def summarize(value: SafeDraftRequest): return default_llm_service.draft("explanation_draft",value)
@llm_router.post("/draft-report-section",response_model=DraftResponse)
def report(value: SafeDraftRequest): return default_llm_service.draft("report_text_draft",value)
@llm_router.post("/draft-recommendations",response_model=DraftResponse)
def recommendations(value: SafeDraftRequest): return default_llm_service.draft("recommendation_draft",value)
