# P1.3-A2.1 Runner OOF Evaluation Integration

## Scope

This phase connects the existing fold loop to the side-channel Evaluation Artifact calculation. It does not add an Artifact Store, API, Results aggregation, Run Service behavior, frontend behavior, or new validation strategies.

## Compatibility boundary

- `run_config(...)` still returns `ExperimentRunResult`.
- `run_experiment(...)` still returns `ExperimentRunResult`.
- `ExperimentRunResult`, ranking, primary scoring, trials, fold scores, best parameters, failed models, and logs retain their existing structure and behavior.
- The new `run_config_with_artifacts(...)` and `run_experiment_with_artifacts(...)` return an internal `ExperimentExecutionBundle`.
- Artifact failures are captured as `ArtifactGenerationFailure` and never change a successful training result into a failed model or failed experiment.

## OOF lifecycle

Each trial owns one `OOFPredictionCollector`. Fold validation positions, true labels, predictions, and optional classifier scores are written to that collector. Only the current model's best-trial OOF data is retained after its search. Across models, only the current global-best candidate's OOF data is retained for the final Full Artifact upgrade. Fitted pipelines and non-best trial predictions are not retained or serialized.

Classification scores use `predict_proba`, then `decision_function`, then unavailable. Score extraction and alignment failures produce structured warnings and do not alter the existing label-based primary metric calculation.

## Artifact detail levels

- Light: scalar metrics, prediction coverage, warnings, confusion matrix, and class metrics; no ROC/PR point arrays and no regression points.
- Full: the global best model only; includes available binary curves or at most 1500 deterministic regression display points.

All metrics are calculated before display data is omitted or sampled. No score is synthesized from predicted labels. No business row identifiers are stored.

## Deferred to A2.2 or later

Artifact persistence and run association, Results Summary, per-model Artifact API, frontend rendering, Group K-Fold, LOGO, train/test split, multiclass curves, and changes to the legacy Evaluator positive-label behavior remain out of scope.

## Test runner stability

The repository pins pytest 7.1.1. On the current Windows environment its optional assertion-expression rewriter becomes CPU-bound while rewriting the sklearn-importing Runner integration test module. `backend/pytest.ini` selects pytest's supported `--assert=plain` mode. This only removes enriched assertion introspection: all tests and assertions are still collected, executed, and able to fail normally; no test is skipped or marked xfail.
