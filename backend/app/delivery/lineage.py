from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
from threading import RLock
from typing import Optional

from app.agent.store import default_lineage_store
from app.delivery.schemas import EntityReference, LineageEdge, LineageGraph
from app.run.store import DEFAULT_RUN_STORE_DIR, PersistentRunStore


class LineageStore:
    def __init__(self, root: Optional[Path] = None):
        self.root = root or (DEFAULT_RUN_STORE_DIR.parent / "lineage")
        self._lock = RLock()

    def append(self, edge: LineageEdge) -> LineageEdge:
        path = self.root / f"{edge.edge_id}.json"
        with self._lock:
            path.parent.mkdir(parents=True, exist_ok=True)
            if not path.exists():
                temp = path.with_suffix(".tmp")
                temp.write_text(edge.model_dump_json(indent=2), encoding="utf-8")
                temp.replace(path)
        return edge

    def list(self) -> list[LineageEdge]:
        values = []
        if not self.root.exists():
            return values
        for path in self.root.glob("*.json"):
            try:
                values.append(LineageEdge.model_validate_json(path.read_text("utf-8")))
            except (OSError, ValueError):
                continue
        return values


class LineageService:
    def __init__(self, run_store: PersistentRunStore, store: Optional[LineageStore] = None):
        self.run_store, self.store = run_store, store or LineageStore()

    def record_run(self, run_id: str) -> None:
        record = self.run_store.get_run(run_id)
        if record is None:
            return
        run = EntityReference(entity_type="run", entity_id=run_id)
        if record.plan_id:
            self._edge(EntityReference(entity_type="plan", entity_id=record.plan_id, revision=str(record.plan_revision or "")), run, "executed_as", "Confirmed Plan")
        if record.experiment_metadata:
            digest = record.reproducibility.dataset_sha256 if record.reproducibility else None
            self._edge(EntityReference(entity_type="dataset", entity_id=record.experiment_metadata.dataset_id, content_sha256=digest), run, "executed_as", "Run evidence")
        if record.reproduction_of_run_id:
            self._edge(EntityReference(entity_type="run", entity_id=record.reproduction_of_run_id), run, "reproduces", "Historical draft")

    def graph(self, run_id: str) -> Optional[LineageGraph]:
        if self.run_store.get_run(run_id) is None:
            return None
        self.record_run(run_id)
        all_edges = self.store.list()
        connected = {f"run:{run_id}"}
        edges = []
        changed = True
        while changed:
            changed = False
            for item in all_edges:
                source_key = f"{item.source.entity_type}:{item.source.entity_id}"
                target_key = f"{item.target.entity_type}:{item.target.entity_id}"
                if item in edges or not ({source_key, target_key} & connected):
                    continue
                edges.append(item)
                before = len(connected)
                connected.update((source_key, target_key))
                changed = changed or len(connected) != before
        entities = {self._key(ref): ref for edge in edges for ref in (edge.source, edge.target)}
        for event in default_lineage_store.list():
            if event.entity_id != run_id and not any(rel.get("run_id") == run_id for rel in event.relations):
                continue
            source = EntityReference(entity_type="agent_round", entity_id=event.round_id or event.session_id)
            target = EntityReference(entity_type="run", entity_id=run_id)
            edges.append(LineageEdge(edge_id=f"agent_{event.lineage_event_id}", source=source, target=target, relation_type="executed_as", created_at=event.timestamp, evidence_source=f"Agent LineageEvent:{event.reason_code}"))
            entities[self._key(source)] = source
            entities[self._key(target)] = target
        root = EntityReference(entity_type="run", entity_id=run_id)
        entities[self._key(root)] = root
        return LineageGraph(root=root, entities=list(entities.values()), edges=edges)

    def _edge(self, source, target, relation, evidence):
        key = f"{source.entity_type}:{source.entity_id}:{relation}:{target.entity_type}:{target.entity_id}"
        self.store.append(LineageEdge(edge_id="edge_" + sha256(key.encode()).hexdigest()[:24], source=source, target=target, relation_type=relation, created_at=datetime.now(timezone.utc), evidence_source=evidence))

    @staticmethod
    def _key(ref):
        return f"{ref.entity_type}:{ref.entity_id}:{ref.revision or ''}"
