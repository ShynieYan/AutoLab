# AutoLab P1.1 Rule-based Analyst Module

## Objective

P1.1 introduces a side-effect-free rule-based Analyst that converts an existing
experiment result and its execution context into the versioned `AnalysisReport`
contract. It does not alter the P0.5 execution chain.

## Inputs

- `ExperimentRunResult`
- `DatasetSummaryV1`
- `ExperimentPlan`
- Optional `CompileFeedback`
- Run and round identifiers
- Optional explicit metric direction

`CompileFeedback` is important because the compiled validation strategy may
differ from the Planner recommendation. The Analyst evaluates the executed
strategy when an adjustment is available.

## Rules

1. Select the direction-aware best valid score.
2. Report the absolute and relative lead over the second model.
3. Calculate population standard deviation from the best trial's fold scores.
4. Warn for small datasets, high missing rates, and severe class imbalance.
5. Warn critically when group columns exist but executed validation is not
   group-aware.

Known minimize metrics include RMSE, MAE, MSE, and log loss. An explicit metric
direction on `AnalystInput` takes precedence over inference.

## Recommendation policy

- `no_valid_model`: no model has a valid score.
- `review_risk`: a critical warning or unstable validation exists.
- `accept_with_warning`: performance is valid and only non-critical warnings
  remain.
- `save_model`: performance is valid and no warning is present.

The Analyst does not emit optimization actions and does not execute another
round.

## Historical-result compatibility

Rule evaluation uses guarded access for optional result fields and nested metric
payloads. Missing rankings result in `no_valid_model`; missing fold scores produce
an informational warning. The module does not require changes to historical P0.5
payloads.

## Excluded integration

- No API route
- No Run Service invocation
- No report file persistence
- No frontend changes
- No LLM calls
- No Optimization Engine
