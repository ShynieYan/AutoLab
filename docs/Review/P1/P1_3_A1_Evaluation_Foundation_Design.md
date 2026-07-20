# P1.3-A1 Evaluation Foundation

## Boundary

This phase implements pure evaluation contracts and calculations only. It does
not modify or invoke Runner, Engine, Run Service, Results aggregation, APIs,
frontend code, Planner, Compiler, or Analyst.

## Data flow

`OOFPredictionCollector` receives validation positions and real fold outputs. It
tracks missing and duplicate writes and aligns two-dimensional score columns to
a supplied global class order. Business row identifiers and source DataFrame
indices are never stored.

`build_evaluation_artifact` consumes finalized OOF data and produces a JSON-safe
`EvaluationArtifact`. Registered model IDs come directly from the existing model
registry. Display names are rejected.

## Classification policy

Positive class resolution is: explicit user value, Boolean `True`, numeric `1`,
then unavailable. An unavailable positive class does not block accuracy, macro
metrics, class metrics, or confusion matrices. Binary ROC and PR outputs remain
unavailable and emit `POSITIVE_LABEL_UNAVAILABLE`.

Score data is accepted only when its source is `predict_proba` or
`decision_function`. Predicted labels are never treated as probabilities.
Multiclass ROC and PR are deferred.

The existing AutoML primary metric evaluator is intentionally unchanged, so P0.5
ranking behavior remains stable. Its implicit positive-class rule is tracked as
separate technical debt.

## Regression policy

Residual is always `y_true - y_pred`. Metrics use all finite predictions. Plot
points are uniformly sampled without replacement to at most 1500 positions with
a fixed seed; sampling never affects metrics.

## Curve policy

AUC uses complete score data. Display curves are limited to 10,000 points using
deterministic index sampling that preserves endpoints. This is a safe A1
baseline; shape-aware simplification is deferred until real payload profiling.

## A2 integration recommendation

Runner should keep only current-trial and best-trial OOF buffers. Artifact
generation failures must be caught outside the training-success path. A new
Artifact Store should receive artifacts separately from `ExperimentRunResult`.
Summary should expose lightweight scalar metrics, coverage, warning codes, and
an optional small confusion matrix; full curves and regression points should be
loaded by model from a separate endpoint.
