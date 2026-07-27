from datetime import datetime
from typing import Any, Literal, Optional
from pydantic import BaseModel, ConfigDict, Field, model_validator
from urllib.parse import urlparse

ProviderType = Literal["openai_compatible", "ollama", "deepseek_glm", "disabled"]
DraftType = Literal["explanation_draft", "report_text_draft", "recommendation_draft"]

class LLMSettingsInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    provider_type: ProviderType = "disabled"
    base_url: str = ""
    model: str = ""
    api_key: Optional[str] = None
    timeout_seconds: int = Field(default=30, ge=1, le=120)
    enabled: bool = False
    privacy_mode: bool = True
    agent_optimization_mode: Literal["rule_based", "llm_guided"] = "rule_based"

    @model_validator(mode="after")
    def validate_provider_endpoint(self):
        if self.enabled and self.provider_type != "disabled":
            parsed=urlparse(self.base_url)
            if parsed.scheme not in {"http","https"} or not parsed.netloc or parsed.username or parsed.password or parsed.query or parsed.fragment:
                raise ValueError("启用 LLM 时必须提供不含账号、查询参数或片段的 HTTP(S) 服务地址。")
            if not self.model.strip(): raise ValueError("启用 LLM 时必须填写模型名称。")
        return self

class LLMSettingsView(BaseModel):
    provider_type: ProviderType
    base_url: str
    model: str
    api_key_configured: bool
    timeout_seconds: int
    enabled: bool
    privacy_mode: bool
    last_connection_status: Literal["untested", "available", "unavailable"]
    last_connection_error: Optional[str] = None
    updated_at: datetime
    effective_mode: Literal["rule", "llm", "rule_fallback"]
    agent_optimization_mode: Literal["rule_based", "llm_guided"]
    agent_mode_effective: Literal["rule_based", "llm_guided", "rule_fallback"]

class SafeDraftRequest(BaseModel):
    dataset_summary: Optional[dict[str, Any]] = None
    experiment_summary: Optional[dict[str, Any]] = None
    evaluation_summary: Optional[dict[str, Any]] = None
    reproducibility_summary: Optional[dict[str, Any]] = None
    deployment_summary: Optional[dict[str, Any]] = None
    user_description: Optional[str] = None

class DraftResponse(BaseModel):
    output_type: DraftType
    content: str
    generated_by: Literal["LLM draft", "rule generated"]
    requires_human_confirmation: Literal[True] = True
    executable: Literal[False] = False
    fallback_reason: Optional[str] = None
