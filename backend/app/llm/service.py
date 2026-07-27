import json
import re
from datetime import datetime, timezone
from pathlib import Path
from threading import RLock
from urllib import request as urlrequest
from urllib.error import URLError, HTTPError
from urllib.parse import urlparse

from app.core.config import SETTINGS_DIR
from app.llm.schemas import DraftResponse, LLMSettingsInput, LLMSettingsView, SafeDraftRequest

_FORBIDDEN_KEY = re.compile(r"(^|_)(api[_-]?key|secret|token|raw|csv|file[_-]?content|workspace[_-]?file|patient|subject[_-]?id|medical[_-]?record)(_|$)", re.I)
_FORBIDDEN_OUTPUT = re.compile(r"\b(executable_plan|confirmed_plan|run_command|agent_action)\b", re.I)
_LOCAL_PATH = re.compile(r"(?:[A-Za-z]:[\\/]|/(?:home|Users|workspace|tmp)/)[^\s]+")

class LLMService:
    def __init__(self, path: Path = SETTINGS_DIR / "llm.json"):
        self.path, self._lock = path, RLock()

    def _raw(self):
        if self.path.is_file():
            try: return json.loads(self.path.read_text("utf-8"))
            except (OSError, ValueError): pass
        return {"provider_type":"disabled","base_url":"","model":"","api_key":"","timeout_seconds":30,"enabled":False,"privacy_mode":True,"agent_optimization_mode":"rule_based","last_connection_status":"untested","last_connection_error":None,"updated_at":datetime.now(timezone.utc).isoformat()}

    def view(self):
        raw = self._raw(); enabled = bool(raw["enabled"] and raw["provider_type"] != "disabled")
        effective = "llm" if enabled and raw["last_connection_status"] == "available" else "rule_fallback" if enabled else "rule"
        requested = raw.get("agent_optimization_mode", "rule_based")
        agent_effective = "llm_guided" if requested == "llm_guided" and effective == "llm" else "rule_fallback" if requested == "llm_guided" else "rule_based"
        return LLMSettingsView(**{k: raw[k] for k in ("provider_type","base_url","model","timeout_seconds","enabled","privacy_mode","last_connection_status","last_connection_error","updated_at")}, api_key_configured=bool(raw.get("api_key")), effective_mode=effective, agent_optimization_mode=requested, agent_mode_effective=agent_effective)

    def save(self, value: LLMSettingsInput):
        with self._lock:
            old = self._raw(); data = value.model_dump()
            data["privacy_mode"] = True
            data["api_key"] = value.api_key if value.api_key is not None else old.get("api_key", "")
            connection_fields = (
                "provider_type", "base_url", "model", "api_key",
                "timeout_seconds", "enabled",
            )
            connection_changed = any(
                data.get(field) != old.get(field)
                for field in connection_fields
            )
            data.update(
                last_connection_status=(
                    "untested" if connection_changed
                    else old.get("last_connection_status", "untested")
                ),
                last_connection_error=(
                    None if connection_changed
                    else old.get("last_connection_error")
                ),
                updated_at=datetime.now(timezone.utc).isoformat(),
            )
            self.path.parent.mkdir(parents=True, exist_ok=True); tmp=self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), "utf-8"); tmp.replace(self.path)
        return self.view()

    def test_connection(self):
        raw=self._raw()
        if not raw["enabled"] or raw["provider_type"] == "disabled": return self._record("unavailable", "LLM 已禁用，当前继续使用规则模式。")
        try:
            endpoint=raw["base_url"].rstrip("/") + ("/api/tags" if raw["provider_type"] == "ollama" else "/models")
            headers={"Accept":"application/json"}
            if raw.get("api_key"): headers["Authorization"]="Bearer "+raw["api_key"]
            with urlrequest.urlopen(urlrequest.Request(endpoint, headers=headers), timeout=raw["timeout_seconds"]) as response:
                if response.status >= 400: raise RuntimeError(f"HTTP {response.status}")
            return self._record("available", None)
        except (URLError, HTTPError, OSError, RuntimeError) as exc: return self._record("unavailable", "连接失败，请检查服务地址、模型、密钥和网络状态。技术信息："+self._sanitize_error(str(exc), raw.get("api_key", "")))

    def _record(self, status, error):
        raw=self._raw(); raw.update(last_connection_status=status,last_connection_error=error,updated_at=datetime.now(timezone.utc).isoformat())
        self.path.parent.mkdir(parents=True, exist_ok=True); self.path.write_text(json.dumps(raw,ensure_ascii=False,indent=2),"utf-8")
        return self.view()

    def draft(self, kind: str, payload: SafeDraftRequest):
        safe=self.safe_payload(payload.model_dump(exclude_none=True)); raw=self._raw(); view=self.view()
        if view.effective_mode != "llm": return self._rule(kind, safe, "LLM 不可用或已禁用，已使用规则模式生成草稿。")
        try:
            endpoint=raw["base_url"].rstrip("/") + ("/api/chat" if raw["provider_type"] == "ollama" else "/chat/completions")
            prompt="Return a non-executable draft based only on these summaries. Never issue commands or modify plans.\n"+json.dumps(safe,ensure_ascii=False)
            body={"model":raw["model"],"messages":[{"role":"user","content":prompt}],"stream":False}
            headers={"Content-Type":"application/json"};
            if raw.get("api_key"): headers["Authorization"]="Bearer "+raw["api_key"]
            with urlrequest.urlopen(urlrequest.Request(endpoint,data=json.dumps(body).encode(),headers=headers,method="POST"),timeout=raw["timeout_seconds"]) as resp: result=json.loads(resp.read())
            content=(result.get("message") or {}).get("content") if raw["provider_type"]=="ollama" else result["choices"][0]["message"]["content"]
            if not isinstance(content,str) or _FORBIDDEN_OUTPUT.search(content): raise ValueError("Unsafe LLM output rejected")
            return DraftResponse(output_type=kind,content=content,generated_by="LLM draft")
        except Exception as exc: return self._rule(kind,safe,self._sanitize_error(str(exc),raw.get("api_key","")))

    def structured_suggestion(self, safe_context: dict):
        """Request JSON only. The caller still validates every field and gates conversion."""
        raw = self._raw()
        if self.view().effective_mode != "llm":
            raise RuntimeError("LLM unavailable")
        safe = self.safe_payload(safe_context)
        prompt = (
            "You are a proposal source, never an executor. Return JSON only: one concise JSON object with keys "
            "observations, risks, proposed_deltas, expected_benefits, expected_costs. "
            "observations items: kind (observed_fact, inferred_issue, recommendation), message, evidence. "
            "proposed_deltas items: change_id, delta_type, field, operation, proposed_value, reason, "
            "evidence, estimated_trial_delta (integer, must be <= 0), requires_reauthorization=true, executable=false. "
            "delta_type must be one of add_candidate_model, remove_candidate_model, adjust_search_budget, "
            "adjust_model_search_space, adjust_trial_allocation, adjust_model_complexity, class_weight, "
            "threshold_tuning, rerun, generate_artifact. operation must be one of add, remove, decrease, "
            "reallocate, narrow, expand, set, review, create, replace. "
            "Allowed fields only: models, search_budget, search_space, trial_allocation, model_complexity, "
            "class_weight, threshold, rerun, report, model_package, deployment_validation. "
            "Never modify target, group, metric, validation, labels, raw data, confirmed plan, or total budget. "
            "Never start a run, create an Agent Action, bypass validators/compiler, upload data, or deploy. "
            "Use only the provided summaries; do not request files, rows, paths, credentials, or logs. "
            "Return at most 2 proposed_deltas and at most 3 observations. Do not wrap JSON in Markdown. "
            'Example JSON: {"observations":[{"kind":"observed_fact","message":"模型排名已记录",'
            '"evidence":["model_evaluation_summary"]}],"risks":[],"proposed_deltas":[],'
            '"expected_benefits":[],"expected_costs":[]}. '
            "Write user-facing text in Simplified Chinese. Use only this summary:\n" +
            json.dumps(safe, ensure_ascii=False)
        )
        endpoint = raw["base_url"].rstrip("/") + ("/api/chat" if raw["provider_type"] == "ollama" else "/chat/completions")
        body = {
            "model": raw["model"],
            "messages": [{"role": "user", "content": prompt}],
            "stream": False,
            "max_tokens": 4096,
        }
        if raw["provider_type"] == "ollama": body["format"] = "json"
        else:
            body["response_format"] = {"type": "json_object"}
            if urlparse(raw["base_url"]).hostname == "api.deepseek.com":
                # V4 defaults to thinking mode. Proposal JSON is more stable and
                # cheaper in deterministic non-thinking mode.
                body["thinking"] = {"type": "disabled"}
        headers = {"Content-Type": "application/json"}
        if raw.get("api_key"): headers["Authorization"] = "Bearer " + raw["api_key"]
        with urlrequest.urlopen(urlrequest.Request(endpoint, data=json.dumps(body).encode(), headers=headers, method="POST"), timeout=raw["timeout_seconds"]) as resp:
            result = json.loads(resp.read())
        content = (result.get("message") or {}).get("content") if raw["provider_type"] == "ollama" else result["choices"][0]["message"]["content"]
        if not isinstance(content, str): raise ValueError("LLM response content missing")
        finish_reason = None if raw["provider_type"] == "ollama" else result["choices"][0].get("finish_reason")
        if finish_reason == "length":
            raise ValueError("LLM JSON response truncated")
        parsed = self.parse_json_object(content)
        return parsed, {"requested": True, "used": True, "prompt_tokens": (result.get("usage") or {}).get("prompt_tokens"), "completion_tokens": (result.get("usage") or {}).get("completion_tokens")}

    @staticmethod
    def parse_json_object(content: str) -> dict:
        """Accept strict JSON and harmless Markdown fences, but never repair semantics."""
        value = content.strip()
        if not value:
            raise ValueError("LLM response content empty")
        if value.startswith("```"):
            lines = value.splitlines()
            if lines and lines[0].strip().casefold() in {"```", "```json"}:
                lines = lines[1:]
            if lines and lines[-1].strip() == "```":
                lines = lines[:-1]
            value = "\n".join(lines).strip()
        try:
            parsed = json.loads(value)
        except json.JSONDecodeError:
            start = value.find("{")
            if start < 0:
                raise
            parsed, end = json.JSONDecoder().raw_decode(value[start:])
            if value[start + end:].strip() not in {"", "```"}:
                raise ValueError("Unexpected text after LLM JSON object")
        if not isinstance(parsed, dict):
            raise ValueError("Structured JSON object required")
        return parsed

    @classmethod
    def safe_payload(cls, value):
        if isinstance(value, dict): return {k:cls.safe_payload(v) for k,v in value.items() if not _FORBIDDEN_KEY.search(k) and not k.casefold().endswith("_path")}
        if isinstance(value, list): return [cls.safe_payload(v) for v in value[:100]]
        if isinstance(value, str): return _LOCAL_PATH.sub("[local-path-redacted]", value)
        return value

    @staticmethod
    def _sanitize_error(value,key): return value.replace(key,"***") if key else value
    @staticmethod
    def _rule(kind,safe,reason): return DraftResponse(output_type=kind,content=f"规则草稿基于以下可用摘要生成：{', '.join(safe.keys()) or '当前可用摘要'}。使用前请核对后端事实。",generated_by="rule generated",fallback_reason=reason)

default_llm_service=LLMService()
