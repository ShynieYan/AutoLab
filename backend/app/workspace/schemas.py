from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


WorkspaceCategory = Literal["uploads", "plans", "experiments", "agent", "exports", "temporary"]


class WorkspaceModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class WorkspaceCategoryUsage(WorkspaceModel):
    category: WorkspaceCategory
    file_count: int = 0
    size_bytes: int = 0


class WorkspaceInventory(WorkspaceModel):
    generated_at: datetime
    total_file_count: int
    total_size_bytes: int
    categories: list[WorkspaceCategoryUsage]
    retention_policy: str


class WorkspaceCleanupRequest(WorkspaceModel):
    categories: list[WorkspaceCategory] = Field(default_factory=lambda: ["temporary"])
    older_than_days: int = Field(default=30, ge=0)


class WorkspaceCleanupCandidate(WorkspaceModel):
    category: WorkspaceCategory
    relative_path: str
    size_bytes: int
    protected: bool
    reason: str
    referenced_by: list[str] = Field(default_factory=list)


class WorkspaceCleanupPlan(WorkspaceModel):
    cleanup_id: str
    created_at: datetime
    expires_at: datetime
    candidates: list[WorkspaceCleanupCandidate]
    deletable_file_count: int
    deletable_size_bytes: int


class WorkspaceCleanupExecuteRequest(WorkspaceModel):
    cleanup_id: str


class WorkspaceCleanupResult(WorkspaceModel):
    cleanup_id: str
    deleted_file_count: int
    deleted_size_bytes: int
    skipped_file_count: int
