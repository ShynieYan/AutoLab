import html, json
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
from uuid import uuid4
from typing import Optional
import re

from app.core.config import REPORTS_DIR
from app.delivery.export_service import ModelExportService, default_model_export_service
from app.delivery.lineage import LineageService
from app.delivery.schemas import AlgorithmReportManifest, EntityReference
from app.evaluation.store import PersistentEvaluationArtifactStore, default_evaluation_artifact_store
from app.run.store import PersistentRunStore, default_run_store
from app.llm.schemas import SafeDraftRequest
from app.llm.service import default_llm_service
from app.advisor.service import default_advisor_service

LIMITATIONS=["Alpha 报告，仅供算法实验审查与人工确认。","本报告不代表临床有效性。","本报告不代表监管合规。","本报告不代表目标设备实测通过；主机测量不能替代设备验证。"]
_SENSITIVE_KEY = __import__("re").compile(r"(^|_)(raw|csv|patient|subject_id|medical_record|api_key|file_content)(_|$)", __import__("re").I)
_SAFE_REPORT_ID=re.compile(r"^report_[a-f0-9]{32}$")
_LOCAL_PATH=re.compile(r"(?:[A-Za-z]:[\\/]|/(?:home|Users|workspace|tmp)/)[^\s\"']+")

class AlgorithmReportService:
    def __init__(self,run_store:PersistentRunStore=default_run_store,root:Path=REPORTS_DIR,exports:ModelExportService=default_model_export_service,artifacts:PersistentEvaluationArtifactStore=default_evaluation_artifact_store):
        self.run_store,self.root,self.exports,self.artifacts=run_store,root,exports,artifacts
        self.lineage=LineageService(run_store)

    def create(self,run_id:str,fmt:str="html",include_llm_draft:bool=False,sections:Optional[list[str]]=None,language:str="zh-CN"):
        if fmt not in {"html","markdown","json"}: raise ValueError("Unsupported report format.")
        record=self.run_store.get_run(run_id)
        if record is None: raise KeyError("Run does not exist.")
        report_id="report_"+uuid4().hex; generated_at=datetime.now(timezone.utc)
        facts=self._facts(record); facts["basic"].update(report_id=report_id,generated_at=generated_at.isoformat())
        suggestions = default_advisor_service.list_for_run(run_id)
        if suggestions:
            facts["llm_experiment_suggestions"] = {
                "notice": "LLM 生成建议草稿，未经人工确认，不代表已执行。",
                "items": [{"suggestion_id": item.suggestion_id, "status": item.status, "created_at": item.created_at.isoformat(), "converted_to_draft": item.status == "converted", "subsequent_run": None} for item in suggestions],
            }
        requested={k:v for k,v in facts.items() if not sections or k in sections}
        requested["basic"],requested["limitations"]=facts["basic"],facts["limitations"]
        selected=self._sanitize(requested)
        generated_by="rule"
        if include_llm_draft:
            draft=default_llm_service.draft("report_text_draft",SafeDraftRequest(experiment_summary=selected.get("experiment"),evaluation_summary=selected.get("evaluation"),reproducibility_summary=selected.get("reproducibility"),deployment_summary=selected.get("deployment_validation")))
            selected["llm_draft"]={"status":"draft_requires_human_confirmation","generated_by":draft.generated_by,"content":draft.content,"executable":False}
            generated_by="llm_draft" if draft.generated_by=="LLM draft" else "rule"
        content=self._render(selected,fmt,language)
        directory=self.root/report_id; directory.mkdir(parents=True,exist_ok=False); suffix={"html":"html","markdown":"md","json":"json"}[fmt]; path=directory/f"algorithm_report.{suffix}"; path.write_text(content,"utf-8")
        checksum=sha256(path.read_bytes()).hexdigest()
        manifest=AlgorithmReportManifest(report_id=report_id,run_id=run_id,source_entities=[EntityReference(entity_type="run",entity_id=run_id)],generated_at=generated_at,generated_by=generated_by,report_format=fmt,content_sections=selected,evidence_references=[],llm_usage={"requested":include_llm_draft,"status":"draft_requires_human_confirmation" if include_llm_draft else "not_used","effective_source":generated_by},limitations=LIMITATIONS,checksum=checksum,file_path=str(path),file_size_bytes=path.stat().st_size)
        (directory/"manifest.json").write_text(manifest.model_dump_json(indent=2),"utf-8")
        self.lineage._edge(EntityReference(entity_type="run",entity_id=run_id),EntityReference(entity_type="report",entity_id=report_id),"reported_as","Algorithm Report Export")
        return manifest

    def get(self,report_id):
        if not _SAFE_REPORT_ID.fullmatch(report_id): return None
        path=self.root/report_id/"manifest.json"
        try: return AlgorithmReportManifest.model_validate_json(path.read_text("utf-8")) if path.is_file() else None
        except (OSError,ValueError): return None

    def list_for_run(self,run_id):
        if self.run_store.get_run(run_id) is None: raise KeyError("Run does not exist.")
        values=[]
        if not self.root.exists(): return values
        for path in self.root.glob("report_*/manifest.json"):
            try:value=AlgorithmReportManifest.model_validate_json(path.read_text("utf-8"))
            except (OSError,ValueError):continue
            if value.run_id==run_id:values.append(value)
        return sorted(values,key=lambda item:item.generated_at,reverse=True)

    def _facts(self,r):
        meta=r.experiment_metadata; plan=r.experiment_plan_snapshot; repro=r.reproducibility; result=r.result; ranking=[x.model_dump(mode="json") for x in result.ranking] if result else []
        exports=self.exports.list_for_run(r.run_id); package=self.exports.manifest(exports[0].export_id) if exports else None; deployment=self.exports.get_deployment_validation(exports[0].export_id) if exports else None
        artifact=self.artifacts.get_model_artifact(r.run_id,result.best_model) if result and result.best_model else None
        evidence_status=repro.evidence_status if repro else "evidence_insufficient"
        return {
          "basic":{"run_id":r.run_id,"experiment_name":r.experiment_id,"schema_version":"1.0"},
          "experiment":{"task_type":getattr(meta,"task_type",None),"dataset":getattr(meta,"dataset_id",None),"target":getattr(meta,"target",None),"group":getattr(meta,"group",None),"metric":getattr(meta,"metric",None),"validation":getattr(meta,"validation",None),"control_mode":r.control_mode,"execution_mode":r.execution_mode},
          "data_summary":{"row_count":getattr(plan,"rows",None),"column_count":getattr(plan,"columns",None),"feature_order":getattr(plan,"feature_columns",[]),"evidence_status":evidence_status},
          "plan":{"confirmed_plan":r.confirmed_plan_snapshot.model_dump(mode="json") if r.confirmed_plan_snapshot else "evidence_insufficient","compiler_feedback":r.compile_feedback.model_dump(mode="json") if r.compile_feedback else "evidence_insufficient"},
          "model_results":{"ranking":ranking,"best_model":getattr(result,"best_model",None),"failed_models":[x.model_dump(mode="json") for x in result.failed_models] if result else []},
          "evaluation":artifact.model_dump(mode="json") if artifact else {"status":"evidence_insufficient"},
          "reproducibility":repro.model_dump(mode="json") if repro else {"status":"evidence_insufficient","historical_evidence_gap":True},
          "lineage":self.lineage.graph(r.run_id).model_dump(mode="json"),
          "model_package":package.model_dump(mode="json") if package else {"status":"evidence_insufficient"},
          "deployment_validation":deployment.model_dump(mode="json") if deployment else {"status":"target_device_validation_required"},
          "limitations":LIMITATIONS,
        }

    @classmethod
    def _sanitize(cls,value):
        if isinstance(value,dict): return {key:cls._sanitize(item) for key,item in value.items() if not _SENSITIVE_KEY.search(key) and not key.casefold().endswith("_path")}
        if isinstance(value,list): return [cls._sanitize(item) for item in value]
        if isinstance(value,Path): return "[local-path-redacted]"
        if isinstance(value,str): return _LOCAL_PATH.sub("[local-path-redacted]",value)
        return value

    @staticmethod
    def _render(facts,fmt,language):
        if fmt=="json": return json.dumps({"schema_version":"1.0","language":language,"content_sections":facts,"limitations":LIMITATIONS},ensure_ascii=False,indent=2,default=str)
        blocks=[]
        for name,value in facts.items(): blocks.append(f"## {name}\n\n```json\n{json.dumps(value,ensure_ascii=False,indent=2,default=str)}\n```")
        md="# AutoLab 算法实验报告 — Alpha\n\n> 仅包含后端事实；如含 LLM 文案，其内容仅为草稿，必须人工确认。\n\n"+"\n\n".join(blocks)
        if fmt=="markdown": return md
        return "<!doctype html><html><head><meta charset='utf-8'><title>AutoLab 算法实验报告</title><style>body{font:15px system-ui;max-width:960px;margin:40px auto;color:#172033}pre{white-space:pre-wrap;background:#f4f6fa;padding:16px;border-radius:8px}h2{margin-top:32px}</style></head><body><h1>AutoLab 算法实验报告 — Alpha</h1><p><strong>仅包含后端事实；如含 LLM 文案，其内容仅为草稿，必须人工确认。</strong></p>"+"".join(f"<h2>{html.escape(k)}</h2><pre>{html.escape(json.dumps(v,ensure_ascii=False,indent=2,default=str))}</pre>" for k,v in facts.items())+"</body></html>"

default_report_service=AlgorithmReportService()
