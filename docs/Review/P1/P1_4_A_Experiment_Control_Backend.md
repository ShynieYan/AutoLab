# P1.4-A Experiment Control backend foundation

## Scope

P1.4-A adds a permission-resolution and candidate-plan validation layer. It is not wired into the existing Planner API, Run Service, Compiler, Engine, Evaluation, or frontend. The P0.5 `ExperimentDraft`, `ExperimentPlan`, and Planner behavior remain unchanged.

## Explicit values

`ExperimentDraft` values alone cannot reliably distinguish a user choice from a serialized default. P1 already provides per-field `FieldConstraint.source`; `source=user` is therefore the explicit-value signal, while `locked` is the additional explicit lock signal used by AI Auto. Old clients omit this metadata and receive the safe compatibility behavior: Draft defaults are not treated as user locks.

The four controlled fields map as follows:

| Control field | Draft value | Candidate Plan value |
| --- | --- | --- |
| `metric` | `metric` | `metric.primary` |
| `validation` | `validation_strategy` | `validation.strategy` |
| `model_selection` | manual `selected_models` | `models.included[].id` |
| `search_budget` | `trial_budget` | `trial_budget` |

## Mode semantics

- AI Auto: Planner may change every unlocked field. A meaningful user value is locked only when its field metadata has `source=user` and `locked=true`.
- Hybrid: every meaningful value marked `source=user` is locked. Auto, empty, and old default values remain Planner-controlled.
- Expert: every meaningful value marked `source=user` is locked. Missing mandatory explicit values produce `MISSING_REQUIRED_EXPERT_CONFIGURATION`; Planner output cannot silently fill them.

`selection_mode` remains a P0 model-selection choice. `ExperimentControl.mode` is the overall Planner permission level. They are deliberately not merged.

## Flow and provenance

`resolve_experiment_constraints()` converts Draft values plus P1 field metadata into structured constraints with `source`, `locked`, `value`, and `reason`. This is the field-level provenance record; provenance is not hidden in natural-language reasons alone.

`review_candidate_plan()` passes a candidate through `validate_plan_constraints()`. The validator reports all locked-field changes, missing Expert configuration, missing candidate fields, and missing constraint metadata. It never mutates a candidate or silently restores a value. Error violations mean a future integration must stop before compilation.

## Compiler boundary

Constraint validation answers whether Planner respected user authority. Engine capability validation answers whether a respected plan can execute. These are different checks. A locked but unsupported choice remains intact at this layer; the existing Plan Validator or Compiler must reject or downgrade it with explicit `CompileFeedback`. P1.4-A does not alter current compiler behavior or wire the control validator into it.

## Deferred integration

P1.4-C should pass resolved constraints into Planner decision points, require candidate validation before compilation, persist decision provenance, and surface any compile adjustment for user confirmation. P1.4-B should make explicit/default intent and AI Auto locks first-class Setup state rather than infer intent from displayed default values.
