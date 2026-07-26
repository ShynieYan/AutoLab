import json
import pickle
import re
import shutil
import sys
import time
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
from platform import platform, python_version
from typing import Optional
from uuid import uuid4

import numpy as np
import pandas as pd
from pydantic import BaseModel

from app.core.config import FINAL_MODELS_DIR
from app.delivery.lineage import LineageService
from app.delivery.reproducibility import runtime_environment
from app.delivery.schemas import (
    DeploymentValidationArtifact, EntityReference, FeatureSchemaItem,
    HostInferenceBenchmark, LineageEdge, MeasurementEvidence,
    ModelPackageFile, ModelPackageManifest,
)
from app.run.store import PersistentRunStore, default_run_store


class ModelExportRecord(BaseModel):
    schema_version: str = "1.0"
    export_id: str
    package_id: Optional[str] = None
    run_id: str
    model_id: str
    status: str
    package_type: str = "zip"
    file_name: str = ""
    file_size_kb: float = 0
    checksum: str = ""
    manifest_summary: str = ""
    evidence_level: str = "measured"
    package_path: str
    manifest_path: str
    deployment_validation_path: Optional[str] = None
    created_at: datetime
    error: Optional[str] = None
    error_message: Optional[str] = None


class ModelExportService:
    def __init__(self, run_store: PersistentRunStore = default_run_store, root: Path = FINAL_MODELS_DIR, lineage: Optional[LineageService] = None):
        self.run_store, self.root = run_store, root
        self.lineage = lineage or LineageService(run_store)

    def create(self, run_id: str, model_id: str) -> ModelExportRecord:
        record = self.run_store.get_run(run_id)
        if record is None:
            raise KeyError("Run does not exist.")
        if record.result is None or record.result.status != "completed" or model_id != record.result.best_model:
            raise ValueError("Only the completed run's final selected model can be exported.")
        artifact = record.result.metrics.get("_final_model_artifact", {})
        if artifact.get("status") != "available" or artifact.get("model_id") != model_id:
            raise ValueError("Final fitted model artifact is unavailable for this run.")
        model_path, schema_path = Path(artifact["path"]), Path(artifact["schema_path"])
        if not model_path.is_file() or not schema_path.is_file():
            raise ValueError("Final model artifact files are missing.")
        export_id = f"export_{uuid4().hex}"
        final_dir = self.root / export_id
        temp_dir = self.root / f".{export_id}.tmp"
        temp_dir.mkdir(parents=True, exist_ok=False)
        try:
            shutil.copy2(model_path, temp_dir / "model_bundle.pkl")
            shutil.copy2(schema_path, temp_dir / "artifact_schema.json")
            if record.experiment_yaml_path and Path(record.experiment_yaml_path).is_file():
                shutil.copy2(record.experiment_yaml_path, temp_dir / "experiment.yaml")
            schema = json.loads(schema_path.read_text("utf-8"))
            (temp_dir / "sample_input.json").write_text(json.dumps(schema["sample_input"], ensure_ascii=False, indent=2), "utf-8")
            (temp_dir / "README.md").write_text(self._readme(run_id, model_id), "utf-8")
            (temp_dir / "validate_model.py").write_text(self._validator_script(), "utf-8")
            valid = self._validate_directory(temp_dir)
            metric = record.result.ranking[0].metric
            score = record.result.ranking[0].score
            files = self._file_inventory(temp_dir)
            model_checksum = self._sha(temp_dir / "model_bundle.pkl")
            package_checksum = self._inventory_checksum(files)
            manifest = ModelPackageManifest(
                package_id=export_id, created_at=datetime.now(timezone.utc),
                source_run_id=run_id, source_plan_id=record.plan_id,
                source_dataset_sha256=record.reproducibility.dataset_sha256 if record.reproducibility else None,
                model_id=model_id, model_name=model_id,
                features=[FeatureSchemaItem.model_validate(item) for item in schema["features"]],
                target_name=schema["target_name"], label_mapping=schema.get("label_mapping", {}),
                best_params=schema.get("best_params", {}),
                metric_summary={metric: score}, metric=metric, score=score,
                preprocessing_summary={"artifact": "serialized fitted pipeline", "feature_count": len(schema["features"])},
                validation_strategy=str(record.experiment_metadata.validation if record.experiment_metadata else "not_recorded"),
                model_file_checksum=model_checksum, package_checksum=package_checksum,
                runtime_environment=runtime_environment(), files=files,
                load_validation_status="passed" if valid else "failed",
                limitations=["Python pickle packages must only be loaded from this trusted local AutoLab workspace.", "Target-device behavior has not been measured."],
            )
            (temp_dir / "manifest.json").write_text(manifest.model_dump_json(indent=2), "utf-8")
            temp_dir.replace(final_dir)
            package_files = self._file_inventory(final_dir)
            value = ModelExportRecord(
                export_id=export_id, package_id=export_id, run_id=run_id, model_id=model_id, status="created",
                file_name=self._download_name(run_id),
                file_size_kb=round(sum(item.size_bytes for item in package_files) / 1024, 2),
                checksum=package_checksum,
                manifest_summary=f"{len(schema['features'])} features; load validation={'passed' if valid else 'failed'}",
                package_path=str(final_dir), manifest_path=str(final_dir / "manifest.json"),
                created_at=datetime.now(timezone.utc),
            )
            self._save(value)
            self._record_lineage(value)
            return value
        except Exception:
            if temp_dir.exists():
                shutil.rmtree(temp_dir)
            raise

    def get(self, export_id: str) -> Optional[ModelExportRecord]:
        if not re.fullmatch(r"export_[A-Za-z0-9_-]+", export_id):
            return None
        path = self.root / "_records" / f"{export_id}.json"
        if not path.is_file():
            path = self.root / export_id / "export_record.json"
        if not path.is_file():
            return None
        try:
            return self._with_health(ModelExportRecord.model_validate_json(path.read_text("utf-8")))
        except (OSError, ValueError):
            return None

    def list_for_run(self, run_id: str) -> list[ModelExportRecord]:
        """Return persisted packages for a run without creating new artifacts."""
        if not self.root.exists():
            return []
        values = []
        paths = list((self.root / "_records").glob("export_*.json")) if (self.root / "_records").exists() else list(self.root.glob("export_*/export_record.json"))
        for path in paths:
            try:
                value = self._with_health(ModelExportRecord.model_validate_json(path.read_text("utf-8")))
            except (OSError, ValueError):
                continue
            if value.run_id == run_id:
                values.append(value)
        return sorted(values, key=lambda item: item.created_at, reverse=True)

    def list_all(self) -> list[ModelExportRecord]:
        if not self.root.exists():
            return []
        values = []
        paths = list((self.root / "_records").glob("export_*.json")) if (self.root / "_records").exists() else list(self.root.glob("export_*/export_record.json"))
        for path in paths:
            try:
                values.append(self._with_health(ModelExportRecord.model_validate_json(path.read_text("utf-8"))))
            except (OSError, ValueError):
                continue
        return sorted(values, key=lambda item: item.created_at, reverse=True)

    def manifest(self, export_id: str) -> Optional[ModelPackageManifest]:
        record = self.get(export_id)
        if record is None:
            return None
        path = Path(record.manifest_path)
        return ModelPackageManifest.model_validate_json(path.read_text("utf-8")) if path.is_file() else None

    def download_files(self, run_id: str, export_id: str) -> tuple[ModelExportRecord, list[Path]]:
        record = self.get(export_id)
        if record is None:
            raise KeyError("模型交付包不存在。")
        if record.run_id != run_id:
            raise PermissionError("模型交付包不属于该 Run。")
        if record.status == "missing":
            raise FileNotFoundError("模型交付包文件已不存在，请重新生成模型交付包。")
        if record.status == "invalid":
            raise ValueError("模型交付包校验失败，请重新生成模型交付包。")
        package = Path(record.package_path).resolve()
        root = self.root.resolve()
        if root not in package.parents or not package.is_dir():
            raise FileNotFoundError("模型交付包文件已不存在，请重新生成模型交付包。")
        return record, [path for path in package.iterdir() if path.is_file() and path.name != "export_record.json"]

    def validate(self, export_id: str) -> bool:
        record = self.get(export_id)
        if record is None:
            raise KeyError(export_id)
        manifest = self.manifest(export_id)
        package = Path(record.package_path)
        for item in manifest.files:
            path = package / item.path
            if not path.is_file() or self._sha(path) != item.sha256:
                return False
        return self._validate_directory(package)

    def deployment_validation(self, export_id: str, repetitions: int = 50) -> DeploymentValidationArtifact:
        record = self.get(export_id)
        if record is None:
            raise KeyError(export_id)
        package = Path(record.package_path)
        valid = self.validate(export_id)
        bundle_path = package / "model_bundle.pkl"
        schema = json.loads((package / "artifact_schema.json").read_text("utf-8"))
        with bundle_path.open("rb") as handle:
            bundle = pickle.load(handle)
        frame = pd.DataFrame(schema["sample_input"])
        pipeline = bundle["pipeline"]
        for _ in range(5):
            pipeline.predict(frame)
        timings = []
        for _ in range(repetitions):
            started = time.perf_counter()
            pipeline.predict(frame)
            timings.append((time.perf_counter() - started) * 1000)
        artifact = DeploymentValidationArtifact(
            artifact_id=f"deployment_{uuid4().hex}", created_at=datetime.now(timezone.utc), export_id=export_id,
            flash=MeasurementEvidence(status="measured", value=max(1, (bundle_path.stat().st_size + 1023) // 1024), unit="KB", method="serialized_final_deployment_bundle"),
            host_inference=HostInferenceBenchmark(
                status="measured", batch_size=len(frame), warmup_runs=5, repetitions=repetitions,
                latency_ms_p50=float(np.percentile(timings, 50)), latency_ms_p95=float(np.percentile(timings, 95)), latency_ms_p99=float(np.percentile(timings, 99)),
                throughput_per_second=float(1000 * len(frame) / np.median(timings)) if np.median(timings) > 0 else None,
                host_environment={"python": python_version(), "platform": platform()},
            ),
            ram=MeasurementEvidence(status="unsupported", method="no_reliable_target_runtime_estimator", assumptions=["Python process or training memory is not a device inference RAM measurement."]),
            target_device=MeasurementEvidence(status="target_device_validation_required", assumptions=["Flash, latency, RAM and output equivalence require validation on the selected target device/runtime."]),
            package_load_valid=valid, input_schema_valid=valid, output_valid=valid,
            limitations=["Latency was measured on the local host, not a medical target device.", "Device runtime RAM is unsupported."],
        )
        path = package / "deployment_validation.json"
        path.write_text(artifact.model_dump_json(indent=2), "utf-8")
        updated = record.model_copy(update={"deployment_validation_path": str(path)})
        self._save(updated)
        target = EntityReference(entity_type="deployment_validation", entity_id=artifact.artifact_id)
        source = EntityReference(entity_type="export", entity_id=export_id)
        self.lineage._edge(source, target, "validated_by", "Deployment Validation Artifact")
        return artifact

    def get_deployment_validation(self, export_id: str) -> Optional[DeploymentValidationArtifact]:
        record = self.get(export_id)
        if record is None or not record.deployment_validation_path:
            return None
        path = Path(record.deployment_validation_path)
        return DeploymentValidationArtifact.model_validate_json(path.read_text("utf-8")) if path.is_file() else None

    def _save(self, value: ModelExportRecord):
        path = Path(value.package_path) / "export_record.json"
        temp = path.with_suffix(".tmp")
        temp.write_text(value.model_dump_json(indent=2), "utf-8")
        temp.replace(path)
        records = self.root / "_records"
        records.mkdir(parents=True, exist_ok=True)
        registry_path = records / f"{value.export_id}.json"
        registry_temp = registry_path.with_suffix(".tmp")
        registry_temp.write_text(value.model_dump_json(indent=2), "utf-8")
        registry_temp.replace(registry_path)

    def _with_health(self, value: ModelExportRecord) -> ModelExportRecord:
        package, manifest = Path(value.package_path), Path(value.manifest_path)
        if not package.is_dir() or not manifest.is_file():
            message = "模型交付包文件已不存在，请重新生成模型交付包。"
            return value.model_copy(update={"package_id": value.package_id or value.export_id, "status": "missing", "error": message, "error_message": message})
        try:
            parsed = ModelPackageManifest.model_validate_json(manifest.read_text("utf-8"))
            if parsed.load_validation_status != "passed":
                message = "模型交付包校验失败，请重新生成模型交付包。"
                return value.model_copy(update={"package_id": value.package_id or value.export_id, "status": "invalid", "error": message, "error_message": message})
            for item in parsed.files:
                file_path = package / item.path
                if not file_path.is_file() or self._sha(file_path) != item.sha256:
                    message = "模型交付包校验失败，请重新生成模型交付包。"
                    return value.model_copy(update={"package_id": value.package_id or value.export_id, "status": "invalid", "error": message, "error_message": message})
        except (OSError, ValueError):
            message = "模型交付包 Manifest 无效，请重新生成模型交付包。"
            return value.model_copy(update={"package_id": value.package_id or value.export_id, "status": "invalid", "error": message, "error_message": message})
        return value.model_copy(update={"package_id": value.package_id or value.export_id, "status": "created", "error": None, "error_message": None})

    def _record_lineage(self, value):
        self.lineage._edge(EntityReference(entity_type="run", entity_id=value.run_id), EntityReference(entity_type="export", entity_id=value.export_id), "exported_as", "Model Package Manifest")

    @staticmethod
    def _validate_directory(directory: Path) -> bool:
        schema = json.loads((directory / "artifact_schema.json").read_text("utf-8"))
        with (directory / "model_bundle.pkl").open("rb") as handle:
            bundle = pickle.load(handle)
        frame = pd.DataFrame(schema["sample_input"])
        prediction = bundle["pipeline"].predict(frame)
        encoder = bundle.get("target_label_encoder")
        values = encoder.inverse_transform(np.asarray(prediction, dtype=int)).tolist() if encoder is not None else [item.item() if isinstance(item, np.generic) else item for item in prediction]
        return values == schema["sample_prediction"]

    @classmethod
    def _file_inventory(cls, directory: Path):
        return [ModelPackageFile(path=path.relative_to(directory).as_posix(), size_bytes=path.stat().st_size, sha256=cls._sha(path)) for path in sorted(directory.iterdir()) if path.is_file()]

    @staticmethod
    def _sha(path: Path):
        digest = sha256()
        with path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(chunk)
        return digest.hexdigest()

    @staticmethod
    def _inventory_checksum(files: list[ModelPackageFile]) -> str:
        value = "\n".join(f"{item.path}:{item.size_bytes}:{item.sha256}" for item in files)
        return sha256(value.encode("utf-8")).hexdigest()

    @staticmethod
    def _download_name(run_id: str) -> str:
        safe = re.sub(r"[^A-Za-z0-9._-]+", "-", run_id).strip(".-")[:80] or "run"
        return f"autolab-model-package-{safe}.zip"

    @staticmethod
    def _readme(run_id, model_id):
        return f"# AutoLab model package\n\nSource run: `{run_id}`  \nModel: `{model_id}`\n\nRun `python validate_model.py` in a compatible trusted Python environment. This package is not target-device code.\n"

    @staticmethod
    def _validator_script():
        return """from pathlib import Path\nimport json, pickle\nimport pandas as pd\nroot=Path(__file__).parent\nschema=json.loads((root/'artifact_schema.json').read_text('utf-8'))\nwith (root/'model_bundle.pkl').open('rb') as f: bundle=pickle.load(f)\nprint(bundle['pipeline'].predict(pd.DataFrame(schema['sample_input'])))\n"""


default_model_export_service = ModelExportService()
