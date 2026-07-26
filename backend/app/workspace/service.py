from datetime import datetime, timedelta, timezone
from pathlib import Path
from threading import RLock
from typing import Dict, Optional
from uuid import uuid4

from app.agent.store import DEFAULT_AGENT_ROOT
from app.evaluation.store import DEFAULT_ARTIFACT_STORE_DIR
from app.run.store import DEFAULT_RUN_STORE_DIR, default_run_store
from app.setup.plan_store import DEFAULT_PLAN_STORE_DIR
from app.core.config import PROJECT_ROOT
from app.workspace.schemas import (
    WorkspaceCategoryUsage, WorkspaceCleanupCandidate, WorkspaceCleanupPlan,
    WorkspaceCleanupRequest, WorkspaceCleanupResult, WorkspaceInventory,
)


class WorkspaceService:
    def __init__(self, roots: Optional[Dict[str, Path]] = None):
        self.roots = roots or {
            "uploads": PROJECT_ROOT / "workspace" / "uploads",
            "plans": DEFAULT_PLAN_STORE_DIR,
            "experiments": DEFAULT_RUN_STORE_DIR,
            "agent": DEFAULT_AGENT_ROOT,
            "exports": PROJECT_ROOT / "workspace" / "final_models",
            "temporary": PROJECT_ROOT / "workspace" / "tmp",
        }
        self._plans: dict[str, WorkspaceCleanupPlan] = {}
        self._lock = RLock()

    def inventory(self) -> WorkspaceInventory:
        usages = []
        for category, root in self.roots.items():
            files = self._files(root)
            usages.append(WorkspaceCategoryUsage(
                category=category, file_count=len(files),
                size_bytes=sum(self._size(path) for path in files),
            ))
        return WorkspaceInventory(
            generated_at=datetime.now(timezone.utc),
            total_file_count=sum(item.file_count for item in usages),
            total_size_bytes=sum(item.size_bytes for item in usages), categories=usages,
            retention_policy="AutoLab 不自动删除实验资产；清理必须先预览并显式执行。被有效 Run 引用的文件受保护。",
        )

    def preview(self, request: WorkspaceCleanupRequest) -> WorkspaceCleanupPlan:
        now = datetime.now(timezone.utc)
        threshold = now - timedelta(days=request.older_than_days)
        protected = self._protected_paths()
        candidates = []
        for category in request.categories:
            root = self.roots[category]
            for path in self._files(root):
                modified = datetime.fromtimestamp(path.stat().st_mtime, timezone.utc)
                if modified > threshold:
                    continue
                resolved = path.resolve()
                is_protected = resolved in protected or category in {"plans", "experiments", "agent", "exports"}
                candidates.append(WorkspaceCleanupCandidate(
                    category=category, relative_path=path.relative_to(root).as_posix(),
                    size_bytes=self._size(path), protected=is_protected,
                    referenced_by=self._export_references(resolved) if category == "exports" else [],
                    reason="有效实验资产或其引用受保护" if is_protected else "超过保留期且未被有效 Run 引用",
                ))
        plan = WorkspaceCleanupPlan(
            cleanup_id=f"cleanup_{uuid4().hex}", created_at=now,
            expires_at=now + timedelta(minutes=15), candidates=candidates,
            deletable_file_count=sum(not item.protected for item in candidates),
            deletable_size_bytes=sum(item.size_bytes for item in candidates if not item.protected),
        )
        with self._lock:
            self._plans[plan.cleanup_id] = plan
        return plan

    def execute(self, cleanup_id: str) -> WorkspaceCleanupResult:
        with self._lock:
            plan = self._plans.pop(cleanup_id, None)
        if plan is None or plan.expires_at < datetime.now(timezone.utc):
            raise ValueError("清理预览不存在或已过期，请重新预览。")
        deleted_count = deleted_size = skipped = 0
        for item in plan.candidates:
            if item.protected:
                skipped += 1
                continue
            root = self.roots[item.category].resolve()
            path = (root / item.relative_path).resolve()
            if root not in path.parents or not path.is_file():
                skipped += 1
                continue
            deleted_size += self._size(path)
            path.unlink()
            deleted_count += 1
            self._remove_empty_parents(path.parent, root)
        return WorkspaceCleanupResult(
            cleanup_id=cleanup_id, deleted_file_count=deleted_count,
            deleted_size_bytes=deleted_size, skipped_file_count=skipped,
        )

    @staticmethod
    def _files(root: Path) -> list[Path]:
        return [path for path in root.rglob("*") if path.is_file()] if root.exists() else []

    @staticmethod
    def _size(path: Path) -> int:
        try:
            return path.stat().st_size
        except OSError:
            return 0

    @staticmethod
    def _remove_empty_parents(directory: Path, root: Path) -> None:
        while directory != root and root in directory.parents:
            try:
                directory.rmdir()
            except OSError:
                break
            directory = directory.parent

    @staticmethod
    def _protected_paths() -> set[Path]:
        paths: set[Path] = set()
        for run in default_run_store.list_runs():
            if run.experiment_yaml_path:
                paths.add(Path(run.experiment_yaml_path).resolve())
            plan = run.experiment_plan_snapshot
            if plan and plan.source_path:
                paths.add(Path(plan.source_path).resolve())
        return paths

    def _export_references(self, path: Path) -> list[str]:
        root = self.roots["exports"].resolve()
        if root not in path.parents:
            return []
        package_id = path.relative_to(root).parts[0]
        record_path = root / "_records" / f"{package_id}.json"
        if not record_path.is_file():
            record_path = root / package_id / "export_record.json"
        try:
            import json
            value = json.loads(record_path.read_text("utf-8"))
            run_id = value.get("run_id")
            return [f"run:{run_id}", f"package:{package_id}"] if run_id else [f"package:{package_id}"]
        except (OSError, ValueError):
            return [f"package:{package_id}"]


default_workspace_service = WorkspaceService()
