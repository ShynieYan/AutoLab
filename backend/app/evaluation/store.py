import json
import re
import tempfile
from copy import deepcopy
from pathlib import Path
from threading import RLock
from typing import Optional

from pydantic import BaseModel, Field

from app.automl.execution_bundle import ArtifactGenerationFailure
from app.evaluation.schemas import EvaluationArtifact, ModelComparisonSummary


BACKEND_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_ARTIFACT_STORE_DIR = BACKEND_ROOT / "workspace" / "experiments"
_SAFE_ID = re.compile(r"^[A-Za-z0-9_-]+$")


class ArtifactStoreFailure(BaseModel):
    run_id: str
    model_id: Optional[str] = None
    code: str = "EVALUATION_ARTIFACT_STORE_FAILED"
    message: str


class ArtifactStoreStatus(BaseModel):
    run_id: str
    available_models: list[str] = Field(default_factory=list)
    generation_failures: list[ArtifactGenerationFailure] = Field(default_factory=list)
    store_failures: list[ArtifactStoreFailure] = Field(default_factory=list)


class PersistentEvaluationArtifactStore:
    """Atomic, run-isolated Artifact persistence without raw rows or business IDs."""

    def __init__(self, root_dir: Optional[Path] = None) -> None:
        self.root_dir = root_dir or DEFAULT_ARTIFACT_STORE_DIR
        self._artifacts: dict[str, dict[str, dict]] = {}
        self._generation_failures: dict[str, list[dict]] = {}
        self._store_failures: dict[str, list[dict]] = {}
        self._comparison_summaries: dict[str, dict] = {}
        self._loaded_runs: set[str] = set()
        self._lock = RLock()

    def save_run_artifacts(self, run_id, artifacts, failures, comparison_summary=None) -> None:
        self._validate_id(run_id, "run_id")
        with self._lock:
            self._ensure_loaded(run_id)
            self._generation_failures[run_id] = [item.model_dump(mode="json") for item in failures]
            if comparison_summary is not None:
                self._comparison_summaries[run_id] = comparison_summary.model_dump(mode="json")
        for model_id, artifact in artifacts.items():
            try:
                self._validate_id(model_id, "model_id")
                payload = self._serialize_artifact(model_id, artifact)
                with self._lock:
                    self._artifacts.setdefault(run_id, {})[model_id] = payload
            except Exception as exc:
                self.record_store_failure(ArtifactStoreFailure(
                    run_id=run_id, model_id=model_id,
                    message=f"Artifact serialization or storage failed: {exc}",
                ))
        try:
            with self._lock:
                self._persist(run_id)
        except Exception as exc:
            self.record_store_failure(ArtifactStoreFailure(
                run_id=run_id, message=f"Artifact persistence failed: {exc}"
            ), persist=False)

    def get_run_artifacts(self, run_id: str) -> dict[str, EvaluationArtifact]:
        with self._lock:
            self._ensure_loaded(run_id)
            payloads = deepcopy(self._artifacts.get(run_id, {}))
        return {key: EvaluationArtifact.model_validate(value) for key, value in payloads.items()}

    def get_model_artifact(self, run_id: str, model_id: str) -> Optional[EvaluationArtifact]:
        with self._lock:
            self._ensure_loaded(run_id)
            payload = deepcopy(self._artifacts.get(run_id, {}).get(model_id))
        return EvaluationArtifact.model_validate(payload) if payload is not None else None

    def get_comparison_summary(self, run_id: str) -> Optional[ModelComparisonSummary]:
        with self._lock:
            self._ensure_loaded(run_id)
            payload = deepcopy(self._comparison_summaries.get(run_id))
        return ModelComparisonSummary.model_validate(payload) if payload is not None else None

    def get_artifact_failures(self, run_id: str) -> list[ArtifactGenerationFailure]:
        with self._lock:
            self._ensure_loaded(run_id)
            payloads = deepcopy(self._generation_failures.get(run_id, []))
        return [ArtifactGenerationFailure.model_validate(item) for item in payloads]

    def get_store_failures(self, run_id: str) -> list[ArtifactStoreFailure]:
        with self._lock:
            self._ensure_loaded(run_id)
            payloads = deepcopy(self._store_failures.get(run_id, []))
        return [ArtifactStoreFailure.model_validate(item) for item in payloads]

    def record_store_failure(self, failure: ArtifactStoreFailure, persist: bool = True) -> None:
        with self._lock:
            self._ensure_loaded(failure.run_id)
            self._store_failures.setdefault(failure.run_id, []).append(failure.model_dump(mode="json"))
            if persist:
                try:
                    self._persist(failure.run_id)
                except OSError:
                    pass

    def get_status(self, run_id: str) -> ArtifactStoreStatus:
        with self._lock:
            self._ensure_loaded(run_id)
            models = sorted(self._artifacts.get(run_id, {}))
        return ArtifactStoreStatus(
            run_id=run_id, available_models=models,
            generation_failures=self.get_artifact_failures(run_id),
            store_failures=self.get_store_failures(run_id),
        )

    def delete_run_artifacts(self, run_id: str) -> None:
        with self._lock:
            self._artifacts.pop(run_id, None)
            self._generation_failures.pop(run_id, None)
            self._store_failures.pop(run_id, None)
            self._comparison_summaries.pop(run_id, None)
            self._loaded_runs.add(run_id)
            path = self._path(run_id)
            if path.exists():
                path.unlink()

    def _ensure_loaded(self, run_id: str) -> None:
        if run_id in self._loaded_runs:
            return
        self._loaded_runs.add(run_id)
        if not _SAFE_ID.fullmatch(run_id):
            return
        path = self._path(run_id)
        if not path.exists():
            return
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
            self._artifacts[run_id] = payload.get("artifacts", {})
            self._generation_failures[run_id] = payload.get("generation_failures", [])
            self._store_failures[run_id] = payload.get("store_failures", [])
            comparison = payload.get("comparison_summary")
            if comparison is not None:
                self._comparison_summaries[run_id] = comparison
        except (OSError, ValueError, TypeError):
            self._store_failures.setdefault(run_id, []).append(ArtifactStoreFailure(
                run_id=run_id, message="Persisted Artifact file could not be read."
            ).model_dump(mode="json"))

    def _persist(self, run_id: str) -> None:
        path = self._path(run_id)
        path.parent.mkdir(parents=True, exist_ok=True)
        temp = path.with_suffix(".tmp")
        payload = {
            "schema_version": "1.2",
            "comparison_summary": self._comparison_summaries.get(run_id),
            "artifacts": self._artifacts.get(run_id, {}),
            "generation_failures": self._generation_failures.get(run_id, []),
            "store_failures": self._store_failures.get(run_id, []),
        }
        temp.write_text(json.dumps(payload, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8")
        temp.replace(path)

    def _path(self, run_id: str) -> Path:
        return self.root_dir / run_id / "evaluation_artifacts.json"

    @staticmethod
    def _validate_id(value: str, field: str) -> None:
        if not _SAFE_ID.fullmatch(value):
            raise ValueError(f"Invalid {field}: {value}")

    @staticmethod
    def _serialize_artifact(model_id: str, artifact: EvaluationArtifact) -> dict:
        if artifact.model_id != model_id:
            raise ValueError(f"Artifact key/model_id mismatch: key={model_id}, artifact={artifact.model_id}")
        return deepcopy(artifact.model_dump(mode="json"))


class InMemoryEvaluationArtifactStore(PersistentEvaluationArtifactStore):
    """Compatibility test store isolated in a temporary directory."""

    def __init__(self) -> None:
        self._temporary_directory = tempfile.TemporaryDirectory(prefix="autolab-artifacts-")
        super().__init__(Path(self._temporary_directory.name))


default_evaluation_artifact_store = PersistentEvaluationArtifactStore()
