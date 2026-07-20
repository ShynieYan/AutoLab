# P1.3-A2.2 Artifact Store and Run Integration

## Scope

The Run Service now calls the A2.1 Bundle entry, persists `bundle.result` in the existing Run Store, then independently attempts to persist `bundle.artifacts` and `bundle.artifact_failures` in an in-memory Evaluation Artifact Store. Results aggregation, APIs, frontend behavior, Analyst rules, and Artifact database persistence are unchanged.

## Storage model

Artifacts use `run_id -> model_id -> serialized JSON payload`. The model key must equal `artifact.model_id`. Saving the same run/model replaces the complete payload atomically under a process-local lock; fields are never merged. Generation and Store failures are held as separate serialized lists. Reads reconstruct Pydantic objects from deep-copied payloads, so caller mutation cannot affect Store state.

Every model is written independently. Serialization failure for one model records `EVALUATION_ARTIFACT_STORE_FAILED` and allows other model Artifacts to remain available. The Store preserves A2.1 Light/Full payloads verbatim and performs no metric recalculation or display-data trimming.

## Failure boundary

The original `ExperimentRunResult` is saved before Artifact persistence. Run-level Store failure and even secondary failure-status recording are swallowed by the diagnostic boundary. They cannot modify ranking, failed models, the completed Run status, or existing Run API behavior. A2.1 generation failures remain distinct as `EVALUATION_ARTIFACT_GENERATION_FAILED`.

## Lifecycle and limitations

The Store contains only serialized Artifact and failure payloads: never Collectors, Pipelines, raw OOF buffers, or business identifiers. It is in-memory, so process restart loses Artifact data while historical Run results remain readable. Missing run/model lookup returns an empty collection or `None`. Cleanup is available through `delete_run_artifacts`; Run deletion integration is deferred.

The internal Artifact service exposes status, per-model lookup, listing, and a lightweight summary conversion that omits curve points, regression points, OOF data, and per-sample predictions. No HTTP route consumes these functions in A2.2.
