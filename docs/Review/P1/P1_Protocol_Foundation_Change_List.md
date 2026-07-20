# AutoLab P1 Protocol Foundation Change List

## Scope

This document records the future frontend and backend changes enabled by the P1
contracts. The protocol-foundation task does not implement any item below and
does not change the P0.5 runtime or API behavior.

## Setup

### New state

- `experiment_control.mode`: `ai_auto`, `hybrid`, or `expert`
- `experiment_control.optimization_enabled`
- Metric, validation, model, and search constraint source and lock state

### Behavior

| Mode | Metric and validation | Model and search |
| --- | --- | --- |
| AI Auto | Planner may decide unlocked values | Planner may decide unlocked values |
| Hybrid | Explicit user values are locked | Planner may decide unlocked values |
| Expert | User values are locked | User values are locked; Planner provides advice only |

The existing `selection_mode` remains separate. It describes model selection,
not the Planner's permission level.

### Future backend contract

Planner preview requests will add `ExperimentControl`. A future validator must
enforce locked fields on the backend; disabled frontend controls are not a
security or integrity boundary.

## Run

P1.0 remains a single synchronous run. The Run page may later display analyzer
status and the number of analysis warnings after an `AnalysisReport` is wired.

The following remain outside P1 protocol foundation:

- Automatic Round 2 execution
- Job queues and asynchronous orchestration
- Multi-round state transitions
- Automatic application of optimization suggestions

`ExperimentRound` is a reserved transport contract only and is not added to the
current `RunRecord`.

## Results

The first intelligent Results integration should consume `AnalysisReport` and
show:

- Recommended model
- Primary metric and score
- Structured recommendation reasons
- Structured warnings and severity
- Overall AI analysis summary

The frontend must not infer AI explanations from leaderboard rows.
`OptimizationSuggestion` should later be displayed as a separate recommendation
area and must not imply that an action was automatically executed.

## Future API impact

No API is changed by the protocol-foundation task. Candidate future endpoints
are:

- `POST /api/v1/datasets/{dataset_id}/profile`
- `POST /api/v1/plans/preview`
- `GET /api/v1/runs/{run_id}/analysis`
- `GET /api/v1/runs/{run_id}/optimization`

These endpoints require a separate design and implementation review before they
are registered in the application.

## Compatibility rules

- Existing P0.5 schemas and import paths remain unchanged.
- Existing API request and response payloads do not require P1 fields.
- P0.5-to-P1 conversion will use a future adapter rather than changing P0.5
  models in place.
- P1 contracts do not activate Analyst, Optimizer, or round orchestration.
