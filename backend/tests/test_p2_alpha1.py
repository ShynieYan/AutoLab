import json
from pathlib import Path
from app.llm.service import LLMService
from app.llm.schemas import LLMSettingsInput, SafeDraftRequest
from app.delivery.report_service import AlgorithmReportService
from app.delivery.code_preview_service import DeploymentCodePreviewService, NOTICE
from app.delivery.export_service import ModelExportRecord
from app.delivery.schemas import FeatureSchemaItem, ModelPackageManifest
from datetime import datetime, timezone

def test_llm_settings_hide_key_and_fallback(tmp_path):
 service=LLMService(tmp_path/"llm.json")
 view=service.save(LLMSettingsInput(provider_type="openai_compatible",base_url="http://127.0.0.1:1/v1",model="test",api_key="top-secret",enabled=True))
 assert view.api_key_configured and "api_key" not in view.model_dump()
 assert "top-secret" not in view.model_dump_json()
 result=service.draft("report_text_draft",SafeDraftRequest(dataset_summary={"rows":3,"raw_rows":[{"patient_id":"x"}]}))
 assert result.generated_by=="rule generated" and result.executable is False
 assert "patient" not in result.content

def test_safe_gateway_strips_raw_and_paths():
 safe=LLMService.safe_payload({"dataset_summary":{"rows":2,"raw_data":[1]},"source_path":"C:/secret/a.csv","api_key":"x"})
 assert safe=={"dataset_summary":{"rows":2}}

def test_llm_routes_never_echo_secret(tmp_path,monkeypatch):
 from app.api import routes_llm
 service=LLMService(tmp_path/"llm.json"); monkeypatch.setattr(routes_llm,"default_llm_service",service)
 response=routes_llm.save_llm_settings(LLMSettingsInput(provider_type="disabled",api_key="secret",enabled=False))
 assert "secret" not in response.model_dump_json() and "api_key" not in response.model_dump()

def test_report_formats_use_backend_facts(tmp_path):
 from app.run.store import PersistentRunStore
 store=PersistentRunStore(tmp_path/"runs"); run=store.create_run("alpha-report")
 service=AlgorithmReportService(run_store=store,root=tmp_path/"reports")
 for fmt in ("html","markdown","json"):
  value=service.create(run.run_id,fmt)
  content=Path(value.file_path).read_text("utf-8")
  assert run.run_id in content and value.checksum
  assert "evidence_insufficient" in content
  assert "临床有效性" in content
  assert value.report_id in content
 assert [item.report_format for item in service.list_for_run(run.run_id)]==["json","markdown","html"]

class FakeExports:
 def __init__(self,root):
  self.root=root; root.mkdir(); (root/"manifest.json").write_text("{}","utf-8")
  self.record=ModelExportRecord(export_id="export_1",run_id="run_1",model_id="m",status="completed",package_path=str(root),manifest_path=str(root/"manifest.json"),created_at=datetime.now(timezone.utc))
  self.value=ModelPackageManifest(package_id="export_1",created_at=datetime.now(timezone.utc),source_run_id="run_1",model_id="m",features=[FeatureSchemaItem(name="age-years",dtype="float")],target_name="label",label_mapping={"0":"negative","1":"positive"})
 def get(self,_):return self.record
 def manifest(self,_):return self.value

def test_code_preview_is_package_based_and_checksums_match(tmp_path):
 class Lineage:
  def _edge(self,*args): pass
 service=DeploymentCodePreviewService(FakeExports(tmp_path/"package"),tmp_path/"previews",Lineage())
 value=service.create("export_1","both",True); root=tmp_path/"previews"/value.preview_id
 assert {x.path for x in value.files}>={"inference_example.py","c_interface_preview.h","DEPLOYMENT_NOTES.md"}
 for item in value.files:
  import hashlib
  assert hashlib.sha256((root/item.path).read_bytes()).hexdigest()==item.sha256
  assert "PREVIEW" in (root/item.path).read_text("utf-8")
 assert "age-years" in (root/"c_interface_preview.h").read_text("utf-8")
 assert "AUTOLAB_LABEL_NEGATIVE = 0" in (root/"c_interface_preview.h").read_text("utf-8")
 assert "AUTOLAB_LABEL_POSITIVE = 1" in (root/"c_interface_preview.h").read_text("utf-8")
 assert "model_bundle.pkl" in (root/"inference_example.py").read_text("utf-8")
 assert service.list_for_export("export_1")[0].preview_id==value.preview_id

def test_code_preview_requires_package(tmp_path):
 class Missing:
  def get(self,_):return None
  def manifest(self,_):return None
 class Lineage:
  def _edge(self,*args): pass
 service=DeploymentCodePreviewService(Missing(),tmp_path,Lineage())
 import pytest
 with pytest.raises(KeyError):service.create("missing")

def test_safe_gateway_redacts_variants_and_local_paths():
 safe=LLMService.safe_payload({"patient_name":"secret","raw_csv_content":"a,b","summary":"see C:\\Users\\name\\workspace\\raw.csv","nested":{"subject_id":"p1","metric":0.9}})
 assert safe=={"summary":"see [local-path-redacted]","nested":{"metric":0.9}}

def test_structured_json_parser_accepts_strict_json_and_markdown_fence():
 assert LLMService.parse_json_object('{"observations":[],"proposed_deltas":[]}')["observations"] == []
 fenced='```json\n{"observations":[],"proposed_deltas":[]}\n```'
 assert LLMService.parse_json_object(fenced)["proposed_deltas"] == []

def test_structured_json_parser_rejects_empty_truncated_and_trailing_text():
 import pytest
 for value in ("", '{"observations":[', '{"observations":[]} unexpected'):
  with pytest.raises((ValueError, json.JSONDecodeError)):
   LLMService.parse_json_object(value)

def test_deepseek_structured_request_disables_thinking_and_sets_output_limit(tmp_path,monkeypatch):
 import app.llm.service as module
 service=LLMService(tmp_path/"llm.json")
 settings=LLMSettingsInput(provider_type="deepseek_glm",base_url="https://api.deepseek.com",model="deepseek-v4-flash",api_key="secret",enabled=True)
 service.save(settings); service._record("available",None)
 captured={}
 class Response:
  def __enter__(self):return self
  def __exit__(self,*_):return None
  def read(self):return json.dumps({"choices":[{"message":{"content":'```json\n{"observations":[],"risks":[],"proposed_deltas":[],"expected_benefits":[],"expected_costs":[]}\n```'},"finish_reason":"stop"}],"usage":{}}).encode()
 def respond(request,**_):
  captured.update(json.loads(request.data))
  return Response()
 monkeypatch.setattr(module.urlrequest,"urlopen",respond)
 parsed,_=service.structured_suggestion({"dataset_summary":{"rows":2}})
 assert parsed["proposed_deltas"]==[]
 assert captured["response_format"]=={"type":"json_object"}
 assert captured["thinking"]=={"type":"disabled"}
 assert captured["max_tokens"]==4096

def test_privacy_mode_cannot_be_disabled(tmp_path):
 service=LLMService(tmp_path/"llm.json")
 assert service.save(LLMSettingsInput(privacy_mode=False)).privacy_mode is True

def test_connection_success_and_failure_are_recorded(tmp_path,monkeypatch):
 import app.llm.service as module
 service=LLMService(tmp_path/"llm.json")
 service.save(LLMSettingsInput(provider_type="openai_compatible",base_url="http://provider/v1",model="m",enabled=True))
 class Response:
  status=200
  def __enter__(self):return self
  def __exit__(self,*_):return None
 monkeypatch.setattr(module.urlrequest,"urlopen",lambda *args,**kwargs:Response())
 assert service.test_connection().last_connection_status=="available"
 def fail(*args,**kwargs):raise module.URLError("offline")
 monkeypatch.setattr(module.urlrequest,"urlopen",fail)
 value=service.test_connection()
 assert value.last_connection_status=="unavailable" and value.effective_mode=="rule_fallback"

def test_saving_only_agent_mode_preserves_successful_connection(tmp_path):
 service=LLMService(tmp_path/"llm.json")
 settings=LLMSettingsInput(provider_type="deepseek_glm",base_url="https://api.deepseek.com",model="deepseek-chat",api_key="secret",enabled=True,agent_optimization_mode="rule_based")
 service.save(settings); service._record("available",None)
 value=service.save(settings.model_copy(update={"api_key":None,"agent_optimization_mode":"llm_guided"}))
 assert value.last_connection_status=="available"
 assert value.effective_mode=="llm"
 assert value.agent_mode_effective=="llm_guided"
 assert value.api_key_configured is True

def test_changing_connection_fields_resets_connection_status(tmp_path):
 service=LLMService(tmp_path/"llm.json")
 settings=LLMSettingsInput(provider_type="deepseek_glm",base_url="https://api.deepseek.com",model="deepseek-chat",api_key="secret",enabled=True)
 service.save(settings); service._record("available",None)
 value=service.save(settings.model_copy(update={"api_key":None,"model":"deepseek-reasoner"}))
 assert value.last_connection_status=="untested"
 assert value.effective_mode=="rule_fallback"

def test_unsafe_llm_output_falls_back_without_execution(tmp_path,monkeypatch):
 import app.llm.service as module
 service=LLMService(tmp_path/"llm.json")
 service.save(LLMSettingsInput(provider_type="openai_compatible",base_url="http://provider/v1",model="m",enabled=True)); service._record("available",None)
 class Response:
  def __enter__(self):return self
  def __exit__(self,*_):return None
  def read(self):return json.dumps({"choices":[{"message":{"content":"run_command: start"}}]}).encode()
 monkeypatch.setattr(module.urlrequest,"urlopen",lambda *args,**kwargs:Response())
 value=service.draft("recommendation_draft",SafeDraftRequest(experiment_summary={"metric":0.8}))
 assert value.generated_by=="rule generated" and value.executable is False and value.requires_human_confirmation is True

def test_enabled_provider_requires_safe_http_url_and_model():
 import pytest
 with pytest.raises(ValueError): LLMSettingsInput(provider_type="openai_compatible",base_url="file:///tmp/secret",model="m",enabled=True)
 with pytest.raises(ValueError): LLMSettingsInput(provider_type="openai_compatible",base_url="https://user:pass@example.com/v1",model="m",enabled=True)
 with pytest.raises(ValueError): LLMSettingsInput(provider_type="openai_compatible",base_url="https://example.com/v1",model="",enabled=True)

def test_resource_ids_cannot_traverse_workspace(tmp_path):
 from app.run.store import PersistentRunStore
 reports=AlgorithmReportService(run_store=PersistentRunStore(tmp_path/"runs"),root=tmp_path/"reports")
 assert reports.get("../settings/llm") is None
 class Missing:
  def get(self,_):return None
  def manifest(self,_):return None
 class Lineage:
  def _edge(self,*args):pass
 previews=DeploymentCodePreviewService(Missing(),tmp_path/"previews",Lineage())
 assert previews.get("../final_models/export_x") is None
