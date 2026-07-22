import json
import re
from pathlib import Path
from threading import RLock
from typing import Generic, Optional, Type, TypeVar

from pydantic import BaseModel

from app.agent.schemas import AgentAction, AgentDecision, AgentRound, AgentSession, CandidatePlan, ExecutablePlan, LineageEvent


T = TypeVar("T", bound=BaseModel)
BACKEND_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_AGENT_ROOT = BACKEND_ROOT / "workspace" / "agent"
_SAFE_ID = re.compile(r"^[A-Za-z0-9_-]+$")


class VersionConflictError(RuntimeError):
    pass


class JsonEntityStore(Generic[T]):
    def __init__(self, root: Path, model: Type[T]):
        self.root, self.model, self._lock = root, model, RLock()

    def save(self, entity_id: str, value: T) -> T:
        self._safe(entity_id)
        with self._lock:
            path = self.root / f"{entity_id}.json"
            path.parent.mkdir(parents=True, exist_ok=True)
            temp = path.with_suffix(".tmp")
            payload = value.model_dump(mode="json")
            temp.write_text(json.dumps(payload, ensure_ascii=False, indent=2, allow_nan=False), "utf-8")
            temp.replace(path)
            return self.model.model_validate(payload)

    def get(self, entity_id: str) -> Optional[T]:
        self._safe(entity_id)
        path = self.root / f"{entity_id}.json"
        if not path.exists():
            return None
        try:
            return self.model.model_validate_json(path.read_text("utf-8"))
        except (OSError, ValueError):
            return None

    def list(self) -> list[T]:
        if not self.root.exists():
            return []
        values = []
        for path in self.root.glob("*.json"):
            item = self.get(path.stem)
            if item is not None:
                values.append(item)
        return values

    @staticmethod
    def _safe(value: str):
        if not _SAFE_ID.fullmatch(value):
            raise ValueError("Unsafe entity id.")


class AgentSessionStore(JsonEntityStore[AgentSession]):
    def __init__(self, root: Optional[Path] = None):
        super().__init__((root or DEFAULT_AGENT_ROOT) / "sessions", AgentSession)

    def update(self, session: AgentSession, expected_version: int) -> AgentSession:
        current = self.get(session.session_id)
        if current is None:
            raise KeyError(session.session_id)
        if current.session_version != expected_version:
            raise VersionConflictError(f"Expected version {expected_version}, found {current.session_version}.")
        return self.save(session.session_id, session.model_copy(update={"session_version": expected_version + 1}))

    def list_plan(self, plan_id: str, status: Optional[str] = None) -> list[AgentSession]:
        values = [item for item in self.list() if item.confirmed_plan_id == plan_id]
        if status:
            values = [item for item in values if item.status == status]
        return sorted(values, key=lambda item: item.created_at, reverse=True)


class AgentRoundStore(JsonEntityStore[AgentRound]):
    def __init__(self, root: Optional[Path] = None):
        super().__init__((root or DEFAULT_AGENT_ROOT) / "rounds", AgentRound)

    def list_session(self, session_id: str):
        return sorted((item for item in self.list() if item.session_id == session_id), key=lambda item: item.round_number)


class LineageStore(JsonEntityStore[LineageEvent]):
    def __init__(self, root: Optional[Path] = None):
        super().__init__((root or DEFAULT_AGENT_ROOT) / "lineage", LineageEvent)

    def append(self, event: LineageEvent):
        if self.get(event.lineage_event_id) is not None:
            return self.get(event.lineage_event_id)
        return self.save(event.lineage_event_id, event)

    def list_session(self, session_id: str):
        return sorted((item for item in self.list() if item.session_id == session_id), key=lambda item: item.timestamp)


default_session_store = AgentSessionStore()
default_round_store = AgentRoundStore()
default_lineage_store = LineageStore()


class AgentObjectStores:
    def __init__(self, root: Optional[Path] = None):
        base = root or DEFAULT_AGENT_ROOT
        self.decisions = JsonEntityStore(base / "decisions", AgentDecision)
        self.actions = JsonEntityStore(base / "actions", AgentAction)
        self.candidate_plans = JsonEntityStore(base / "candidate_plans", CandidatePlan)
        self.executable_plans = JsonEntityStore(base / "executable_plans", ExecutablePlan)


default_object_stores = AgentObjectStores()
