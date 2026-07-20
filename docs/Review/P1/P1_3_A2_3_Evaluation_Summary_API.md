# P1.3-A2.3 Evaluation Summary and Artifact API

## Summary extension

`ExperimentSummaryResponse` gains one optional `evaluation_summary` field. The original `run`, `result`, and `analysis` fields and all existing request contracts remain unchanged. Models are emitted in the original ranking order, and `best_model_id` is copied from `ExperimentRunResult`.

Each model summary contains only availability, explicit Artifact detail level, task type, scalar metrics, prediction coverage, warning codes, and an optional confusion matrix. It never contains curve points, regression points, OOF positions, scores, predictions, Pipelines, or model objects. Confusion matrices with more than 20 labels are omitted while `confusion_matrix_available_in_detail` remains true.

An empty or restarted in-memory Artifact Store yields HTTP 200 from the existing Summary route with `available=false` and `unavailable_reason=evaluation_artifact_not_generated`. Artifact status or conversion failures are isolated from the existing Analyst output and yield `evaluation_summary_unavailable`.

## Detail API

`GET /api/run/{run_id}/evaluation/{model_id}` validates the Run first and then validates model membership against successful ranking and metric keys. It never uses the Artifact Store alone as authorization.

- Missing Run: 404 with `run_not_found`.
- Model not belonging to the Run: 404 with `model_not_found_for_run`.
- Existing Run/model without Artifact: 200 with `available=false` and `artifact_not_available`.
- Available Artifact: 200 with the complete stored Light or Full Artifact.

The route only retrieves previously calculated data. It does not calculate metrics, access OOF buffers, or regenerate Artifacts.

## Compatibility

`POST /api/run/start`, `GET /api/run/{run_id}`, and `GET /api/run/{run_id}/result` are unchanged. `/result` remains exactly `ExperimentRunResult`. No frontend, Runner, Engine, Run Service, Planner, Analyst, or Evaluation calculation code is changed in this phase.
