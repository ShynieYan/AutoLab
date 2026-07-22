import json, re, shutil
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
from uuid import uuid4

from app.core.config import CODE_PREVIEWS_DIR
from app.delivery.export_service import ModelExportService, default_model_export_service
from app.delivery.schemas import DeploymentCodePreview, ModelPackageFile
from app.delivery.lineage import LineageService
from app.delivery.schemas import EntityReference
from app.run.store import default_run_store

NOTICE="PREVIEW ONLY — 仅用于交接和人工改造；未经过目标设备编译、设备性能验证或数值一致性验证，不代表生产可用或设备部署完成。"
_SAFE_EXPORT_ID=re.compile(r"^export_[a-f0-9]+$")
_SAFE_PREVIEW_ID=re.compile(r"^preview_[a-f0-9]{32}$")
class DeploymentCodePreviewService:
    def __init__(self,exports:ModelExportService=default_model_export_service,root:Path=CODE_PREVIEWS_DIR,lineage=None): self.exports,self.root=exports,root; self.lineage=lineage or LineageService(default_run_store)
    def create(self,export_id,target="both",include_notes=True):
        if target not in {"python","c-interface","both"}: raise ValueError("Unsupported target.")
        if not _SAFE_EXPORT_ID.fullmatch(export_id): raise KeyError("Model Package ID is invalid.")
        record=self.exports.get(export_id); manifest=self.exports.manifest(export_id)
        if record is None or manifest is None: raise KeyError("Create a model package before generating a deployment code Preview.")
        preview_id="preview_"+uuid4().hex; directory=self.root/preview_id; directory.mkdir(parents=True,exist_ok=False)
        try:
            if target in {"python","both"}: (directory/"inference_example.py").write_text(self._python(manifest),"utf-8")
            if target in {"c-interface","both"}:
                (directory/"c_interface_preview.h").write_text(self._header(manifest),"utf-8"); (directory/"c_interface_preview.c").write_text(self._c(manifest),"utf-8")
            if include_notes: (directory/"DEPLOYMENT_NOTES.md").write_text(self._notes(manifest),"utf-8")
            (directory/"README_PREVIEW.md").write_text(f"# AutoLab Deployment Code Preview\n\n> {NOTICE}\n\nSource package: `{manifest.package_id}`\n", "utf-8")
            source_checksum=sha256(Path(record.manifest_path).read_bytes()).hexdigest(); files=[ModelPackageFile(path=p.name,size_bytes=p.stat().st_size,sha256=sha256(p.read_bytes()).hexdigest()) for p in sorted(directory.iterdir()) if p.is_file()]
            value=DeploymentCodePreview(preview_id=preview_id,export_id=export_id,package_id=manifest.package_id,run_id=manifest.source_run_id,generated_at=datetime.now(timezone.utc),target_language=target,files=files,limitations=[NOTICE,"No production MCU project or runtime conversion is included."],warnings=["Feature order and preprocessing must be preserved exactly.","Flash/RAM/latency require target-device measurement."],source_manifest_checksum=source_checksum)
            (directory/"manifest.json").write_text(value.model_dump_json(indent=2),"utf-8")
            self.lineage._edge(EntityReference(entity_type="export",entity_id=export_id),EntityReference(entity_type="code_preview",entity_id=preview_id),"previewed_as","Deployment Code Preview V1")
            return value
        except Exception:
            shutil.rmtree(directory,ignore_errors=True); raise
    def get(self,preview_id):
        if not _SAFE_PREVIEW_ID.fullmatch(preview_id): return None
        p=self.root/preview_id/"manifest.json"
        try:return DeploymentCodePreview.model_validate_json(p.read_text("utf-8")) if p.is_file() else None
        except (OSError,ValueError):return None
    def list_for_export(self,export_id):
        if not _SAFE_EXPORT_ID.fullmatch(export_id) or self.exports.get(export_id) is None: raise KeyError("Model Package does not exist.")
        values=[]
        if not self.root.exists(): return values
        for path in self.root.glob("preview_*/manifest.json"):
            try:value=DeploymentCodePreview.model_validate_json(path.read_text("utf-8"))
            except (OSError,ValueError):continue
            if value.export_id==export_id:values.append(value)
        return sorted(values,key=lambda item:item.generated_at,reverse=True)
    def archive(self,preview_id):
        if self.get(preview_id) is None:return None
        return Path(shutil.make_archive(str(self.root/preview_id),"zip",self.root/preview_id))
    @staticmethod
    def _safe(name): return re.sub(r"\W+","_",name).strip("_") or "feature"
    def _python(self,m):
        names=[x.name for x in m.features]; sample={x.name:0 for x in m.features}
        return f'''"""{NOTICE}\nCopy this file into the trusted model package directory, or update MODEL_PACKAGE_DIR.\n"""\nfrom pathlib import Path\nimport pickle\nimport pandas as pd\nFEATURE_ORDER={names!r}\nLABEL_MAPPING={m.label_mapping!r}\nMODEL_PACKAGE_DIR=Path(__file__).resolve().parent\nmodel_path=MODEL_PACKAGE_DIR / "model_bundle.pkl"\nif not model_path.is_file(): raise FileNotFoundError("Place this Preview in the Model Package directory containing model_bundle.pkl")\nwith model_path.open("rb") as handle:\n    bundle=pickle.load(handle)\nrow={sample!r}\nif list(row) != FEATURE_ORDER: raise ValueError("Feature order mismatch")\nframe=pd.DataFrame([row],columns=FEATURE_ORDER)\npred=bundle["pipeline"].predict(frame)\nencoder=bundle.get("target_label_encoder")\noutput=encoder.inverse_transform(pred.astype(int)).tolist() if encoder is not None else [LABEL_MAPPING.get(str(item),item) for item in pred.tolist()]\nprint(output)\nif hasattr(bundle["pipeline"], "predict_proba"): print(bundle["pipeline"].predict_proba(frame).tolist())\n'''
    def _header(self,m):
        fields="\n".join(f"  double {self._safe(x.name)}; /* source feature: {x.name}; dtype: {x.dtype} */" for x in m.features); labels="\n".join(f"  AUTOLAB_LABEL_{self._safe(str(label)).upper()} = {code}, /* manifest mapping: {code} -> {label} */" for code,label in self._labels(m.label_mapping)) or "  AUTOLAB_LABEL_UNKNOWN = 0,"
        return f"/* {NOTICE} */\n#ifndef AUTOLAB_C_INTERFACE_PREVIEW_H\n#define AUTOLAB_C_INTERFACE_PREVIEW_H\ntypedef struct {{\n{fields}\n}} AutoLabFeaturesPreview;\ntypedef enum {{\n{labels}\n}} AutoLabLabelPreview;\ntypedef enum {{ AUTOLAB_PREVIEW_OK=0, AUTOLAB_PREVIEW_INVALID_INPUT=-1, AUTOLAB_PREVIEW_NOT_IMPLEMENTED=-2 }} AutoLabPreviewError;\nint autolab_predict_preview(const AutoLabFeaturesPreview* input, AutoLabLabelPreview* output);\n#endif\n"
    @staticmethod
    def _c(m): return f'/* {NOTICE} */\n#include "c_interface_preview.h"\nint autolab_predict_preview(const AutoLabFeaturesPreview* input, AutoLabLabelPreview* output) {{\n  if (!input || !output) return AUTOLAB_PREVIEW_INVALID_INPUT;\n  /* TODO: manually port preprocessing and validated runtime inference for {m.model_id}. */\n  return AUTOLAB_PREVIEW_NOT_IMPLEMENTED;\n}}\n'
    @staticmethod
    def _labels(mapping):
        values=[]
        for index,(key,value) in enumerate(mapping.items()):
            if str(key).lstrip("-").isdigit(): values.append((int(key),value))
            elif isinstance(value,int): values.append((value,key))
            else: values.append((index,value))
        return values
    @staticmethod
    def _notes(m): return f"# Deployment Notes — Preview\n\n> {NOTICE}\n\nPython 示例不包含模型文件；请将其放入可信 Model Package 目录后运行。\n\n## Input features (ordered)\n"+"\n".join(f"- `{x.name}` ({x.dtype}, required={x.required})" for x in m.features)+f"\n\n## Output mapping\n```json\n{json.dumps(m.label_mapping,ensure_ascii=False,indent=2)}\n```\n\n## Manual checklist\n- Reproduce preprocessing.\n- Compile on the target device.\n- Measure Flash, RAM, and latency.\n- Verify numerical and label equivalence.\n- Review unsupported operations and limitations.\n"
default_code_preview_service=DeploymentCodePreviewService()
