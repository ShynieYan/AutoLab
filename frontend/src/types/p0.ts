export type ColumnSummary = {
  name: string;
  dtype: string;
  missing_count?: number;
  missing_ratio: number;
  unique_count: number;
  role_hint?: string | null;
};

export type DatasetSummary = {
  dataset_id: string;
  filename: string;
  source_path?: string | null;
  file_size_bytes?: number;
  format: string;
  rows: number;
  columns: number;
  preview: Record<string, unknown>[];
  column_summaries: ColumnSummary[];
  target_candidates: string[];
  group_candidates: string[];
};

export type FullDatasetPreview = {
  dataset_id: string;
  filename: string;
  rows: number;
  columns: number;
  data: Record<string, unknown>[];
};

export type ExperimentDraft = {
  experiment_name: string;
  dataset_id: string;
  target_column: string;
  feature_mode: "all_except_target" | "manual";
  feature_columns: string[];
  group_column: string | null;
  positive_label?: string | null;
  metric: string;
  validation_strategy: string;
  trial_budget: "quick" | "standard" | "deep";
  selection_mode: "agent_auto" | "manual";
  selected_models: string[];
  flash_limit_enabled: boolean;
  flash_limit_kb: number | null;
  ram_limit_enabled: boolean;
  ram_limit_kb: number | null;
  notes?: string | null;
};

export type PlannerWarning = {
  level: "info" | "warning" | "error";
  code: string;
  message: string;
};

export type PlannerPreview = {
  plan_id: string;
  experiment_name: string;
  planner_source: "rule_based" | "llm" | "mock";
  task_type: string;
  recommended_metric: string;
  validation_strategy: string;
  candidate_models: string[];
  warnings: PlannerWarning[];
  yaml_preview: string;
};

export type PlanReason = {
  code: string;
  message: string;
};

export type PlanTask = {
  task_type: "classification" | "regression";
  subtype?: string | null;
  positive_label?: string | null;
  reasons: PlanReason[];
};

export type PlanMetric = {
  primary: string;
  reasons: PlanReason[];
};

export type PlanValidation = {
  strategy: string;
  group_column?: string | null;
  folds?: number | null;
  reasons: PlanReason[];
};

export type PlanModel = {
  id: string;
  display_name: string;
  reasons: PlanReason[];
};

export type ExcludedModel = {
  id: string;
  display_name: string;
  reason_code: string;
  reason: string;
  severity: "info" | "warning" | "error";
};

export type ExperimentPlan = {
  schema_version: string;
  planner_source: "rule_based";
  experiment_name: string;
  dataset_id: string;
  filename: string;
  source_path?: string | null;
  rows: number;
  columns: number;
  trial_budget?: ExperimentDraft["trial_budget"];
  target_column: string;
  feature_columns: string[];
  group_column?: string | null;
  task: PlanTask;
  metric: PlanMetric;
  validation: PlanValidation;
  models: {
    included: PlanModel[];
    excluded: ExcludedModel[];
  };
  resource_constraints?: {
    flash_limit_enabled: boolean;
    flash_limit_kb: number | null;
    ram_limit_enabled: boolean;
    ram_limit_kb: number | null;
  };
  warnings: PlannerWarning[];
  reasons: PlanReason[];
  yaml_preview: string;
};

export type ExperimentLifecycle = "Draft" | "Running" | "Finished";

export type ConfirmedPlan = {
  plan_id: string;
  experiment_name: string;
  planner_source:
    PlannerPreview["planner_source"] | ExperimentPlan["planner_source"];
  task_type: string;
  metric: string;
  validation_strategy: string;
  candidate_models: string[];
  dataset_id: string;
  target_column: string;
  group_column: string | null;
  trial_budget: ExperimentDraft["trial_budget"];
  experiment_plan: ExperimentPlan;
};

export type CompileModelRef = {
  id: string;
  display_name: string;
  source: "planner";
};

export type FilteredModel = {
  id: string;
  display_name: string;
  reason_code:
    | "unsupported_by_engine"
    | "unsupported_for_task"
    | "dependency_missing"
    | "resource_guard"
    | "compiler_policy";
  reason: string;
  severity: "info" | "warning" | "error";
  planner_recommended: boolean;
};

export type ValidationAdjustment = {
  field: "validation.strategy" | "validation.group_column";
  original_value: string | null;
  compiled_value: string | null;
  reason_code: "engine_mvp_limitation" | "unsupported_by_engine";
  reason: string;
};

export type CompileFeedback = {
  recommended_models: CompileModelRef[];
  executed_models: CompileModelRef[];
  filtered_models: FilteredModel[];
  validation_adjustments: ValidationAdjustment[];
};

export type ExperimentRunStatus = {
  run_id?: string;
  experiment_id: string;
  status: "queued" | "running" | "completed" | "failed";
  current_stage: string;
  current_model: string | null;
  completed_models: string[];
  failed_models: string[];
  log_lines: string[];
  compile_feedback?: CompileFeedback | null;
  plan_id?: string | null;
  plan_revision?: number | null;
  control_mode?: "ai_auto" | "hybrid" | "expert" | null;
  confirmed_at?: string | null;
};

export type ModelRankingItem = {
  rank: number;
  model_id: string;
  score: number;
  metric: string;
  best_params: Record<string, unknown>;
  fit_time_sec: number;
};

export type FailedModelItem = {
  model_id: string;
  error: string;
};

export type ExperimentRunResult = {
  status: "completed" | "failed";
  experiment_id: string;
  best_model: string | null;
  ranking: ModelRankingItem[];
  metrics: Record<string, Record<string, unknown>>;
  failed_models: FailedModelItem[];
  logs: string[];
};

export type ResultSummary = {
  experiment_id: string;
  experiment_name: string;
  task_type: string;
  primary_metric: string;
  best_model: string;
  deployment_model: string;
  ranking: Array<Record<string, unknown>>;
  config_files: string[];
};

export type AnalysisReport = {
  schema_version: "1.0";
  experiment_id: string;
  run_id: string;
  round_id: number;
  best_model: string | null;
  primary_metric: string;
  metric_direction: "maximize" | "minimize";
  score: number | null;
  recommendation:
    | "save_model"
    | "accept_with_warning"
    | "optimize"
    | "review_risk"
    | "no_valid_model";
  reasons: Array<{ code: string; message: string }>;
  warnings: Array<{
    code: string;
    severity: "info" | "warning" | "critical";
    message: string;
  }>;
  summary: string;
};

export type EvaluationDetailLevel = "light" | "full" | "unavailable";

export type PredictionCoverage = {
  original_count: number;
  predicted_count: number;
  missing_count: number;
  duplicate_count: number;
  complete_oof: boolean;
};

export type EvaluationWarning = {
  code: string;
  message: string;
  severity: "info" | "warning" | "critical";
};

export type ConfusionMatrixArtifact = {
  labels: string[];
  matrix: number[][];
  normalized_matrix: number[][] | null;
};

export type ClassMetricItem = {
  label: string;
  precision: number | null;
  recall: number | null;
  f1: number | null;
  support: number;
};

export type CurveArtifact = {
  curve_type: "roc" | "precision_recall";
  x: number[];
  y: number[];
  thresholds: number[] | null;
  auc: number | null;
  source: "predict_proba" | "decision_function" | null;
  positive_label: string | null;
};

export type ClassificationEvaluation = {
  labels: string[];
  positive_label: string | null;
  positive_label_source:
    | "user"
    | "conventional_boolean"
    | "conventional_numeric_one"
    | "model_class_order"
    | "unavailable";
  confusion_matrix: ConfusionMatrixArtifact;
  class_metrics: ClassMetricItem[];
  accuracy: number | null;
  precision: number | null;
  recall: number | null;
  f1: number | null;
  macro_precision: number | null;
  macro_recall: number | null;
  macro_f1: number | null;
  weighted_f1: number | null;
  roc_auc: number | null;
  pr_auc: number | null;
  roc_curve: CurveArtifact | null;
  precision_recall_curve: CurveArtifact | null;
  roc_status: "available" | "not_applicable" | "not_generated" | "generation_failed";
  pr_status: "available" | "not_applicable" | "not_generated" | "generation_failed";
  roc_unavailable_reason: string | null;
  pr_unavailable_reason: string | null;
  score_source: "predict_proba" | "decision_function" | "unavailable";
  score_unavailable_reason: string | null;
};

export type PlotSampleMetadata = {
  sampled: boolean;
  original_count: number;
  display_count: number;
  sampling_method: string | null;
  random_seed: number | null;
};

export type RegressionPoint = {
  sample_position: number;
  true_value: number;
  predicted_value: number;
  residual: number;
};

export type RegressionEvaluation = {
  mae: number | null;
  mse: number | null;
  rmse: number | null;
  r2: number | null;
  points: RegressionPoint[];
  sample_metadata: PlotSampleMetadata;
};

export type ResidualSummaryArtifact = {
  mean: number | null; std: number | null; median: number | null;
  p05: number | null; p25: number | null; p75: number | null; p95: number | null;
  minimum: number | null; maximum: number | null;
};

export type FoldStabilityArtifact = {
  metric: string;
  scores: number[];
  mean: number | null;
  std: number | null;
  minimum: number | null;
  maximum: number | null;
  fold_count: number;
  status: "available" | "unavailable";
  unavailable_reason: string | null;
};

export type ModelResourceArtifact = {
  fit_time_sec: number | null;
  search_evaluation_time_sec: number | null;
  serialized_size_kb: number | null;
  size_measurement: "serialized_deployment_bundle" | null;
  inference_status: "available" | "not_applicable" | "not_generated" | "generation_failed";
  inference_latency_median_ms: number | null;
  inference_latency_p95_ms: number | null;
  inference_benchmark_samples: number;
  inference_benchmark_repeats: number;
  inference_unavailable_reason: string | null;
};

export type DiagnosticStatus = "available" | "not_applicable" | "unavailable" | "generation_failed" | "not_generated";

export type LearningCurveArtifact = {
  status: DiagnosticStatus;
  metric: string;
  metric_direction: "maximize" | "minimize";
  points: Array<{
    train_fraction: number; train_size: number; train_score: number; validation_score: number;
    train_score_std: number; validation_score_std: number; successful_folds: number;
  }>;
  requested_fractions: number[];
  validation_strategy: string;
  random_seed: number;
  diagnostic_time_sec: number;
  missing_reasons: string[];
  unavailable_reason: string | null;
};

export type PermutationImportanceArtifact = {
  status: DiagnosticStatus;
  metric: string;
  metric_direction: "maximize" | "minimize";
  items: Array<{ rank: number; feature_name: string; importance_mean: number; importance_std: number }>;
  n_repeats: number;
  random_seed: number;
  evaluated_folds: number;
  evaluated_sample_count: number;
  diagnostic_time_sec: number;
  feature_limit: number;
  truncated: boolean;
  unavailable_reason: string | null;
  limitations: string[];
};

export type EvaluationArtifact = {
  schema_version: "1.0" | "1.1" | "1.2";
  detail_level: "light" | "full";
  model_id: string;
  trial_id: number | string | null;
  task_type:
    "binary_classification" | "multiclass_classification" | "regression";
  validation_strategy: string;
  primary_metric: string;
  prediction_coverage: PredictionCoverage;
  scalar_metrics: Record<string, number | null>;
  classification: ClassificationEvaluation | null;
  regression: RegressionEvaluation | null;
  residual_summary?: ResidualSummaryArtifact | null;
  fold_stability?: FoldStabilityArtifact | null;
  resources?: ModelResourceArtifact | null;
  best_params?: Record<string, unknown>;
  learning_curve?: LearningCurveArtifact | null;
  permutation_importance?: PermutationImportanceArtifact | null;
  warnings: EvaluationWarning[];
};

export type ModelComparisonRow = {
  rank: number | null;
  model_id: string;
  display_name: string;
  model_type: string;
  primary_metric: string;
  primary_score: number | null;
  fit_time_sec: number | null;
  inference_status: "available" | "not_applicable" | "not_generated" | "generation_failed";
  inference_latency_median_ms: number | null;
  inference_latency_p95_ms: number | null;
  model_size_kb: number | null;
  fold_stability: FoldStabilityArtifact | null;
  status: "completed" | "failed";
  is_best: boolean;
  detail_level: EvaluationDetailLevel;
  roc_status: "available" | "not_applicable" | "not_generated" | "generation_failed";
  pr_status: "available" | "not_applicable" | "not_generated" | "generation_failed";
  warning_codes: string[];
  error: string | null;
};

export type ModelComparisonSummary = {
  schema_version: "1.1" | "1.2";
  run_id: string | null;
  task_type: "classification" | "regression";
  primary_metric: string;
  metric_direction: "maximize" | "minimize";
  best_model_id: string | null;
  rows: ModelComparisonRow[];
  generation_failures: Array<{ model_id: string; code: string; message: string }>;
  limitations: string[];
};

export type EvaluationModelSummary = {
  model_id: string;
  available: boolean;
  detail_level: EvaluationDetailLevel;
  task_type: string | null;
  scalar_metrics: Record<string, number | null>;
  prediction_coverage: PredictionCoverage | null;
  warning_codes: string[];
  confusion_matrix: ConfusionMatrixArtifact | null;
  confusion_matrix_available_in_detail: boolean;
};

export type EvaluationSummary = {
  available: boolean;
  best_model_id: string | null;
  models: EvaluationModelSummary[];
  generation_failure_count: number;
  store_failure_count: number;
  unavailable_reason: string | null;
};

export type EvaluationArtifactResponse = {
  available: boolean;
  run_id: string;
  model_id: string;
  reason: string | null;
  artifact: EvaluationArtifact | null;
};

export type ExperimentSummaryResponse = {
  run: {
    run_id: string;
    experiment_id: string;
    status: "QUEUED" | "RUNNING" | "COMPLETED" | "FAILED";
    error?: string | null;
    presentation?: ResultPresentationContext | null;
  };
  result: ExperimentRunResult;
  analysis: AnalysisReport;
  evaluation_summary?: EvaluationSummary | null;
  experiment_source?: ExperimentSourceSummary | null;
  model_display_names?: Record<string, string>;
  model_comparison?: ModelComparisonSummary | null;
};

export type ResultPresentationContext = {
  experiment_name: string | null;
  dataset_id: string | null;
  dataset_name: string | null;
  task_type: string | null;
  target: string | null;
  group: string | null;
  metric: string | null;
  validation: string | null;
  model_ids: string[];
  search_budget: string | null;
  resource_constraints: Record<string, unknown>;
  plan_available: boolean;
  source:
    "confirmed_plan" | "experiment_plan" | "run_metadata" | "legacy_result";
  missing_fields: string[];
};

export type ExperimentDecisionExplanation = {
  field: string;
  label: string;
  value: unknown;
  display_value: string | null;
  source: "user" | "planner" | "default";
  locked: boolean;
  reason: string;
};

export type ExperimentSourceSummary = {
  plan_id: string;
  revision: number;
  control_mode: "ai_auto" | "hybrid" | "expert";
  confirmed_at: string;
  dataset_id: string;
  task_type: string;
  target: string;
  group: string | null;
  metric: string;
  validation: string;
  models: string[];
  search_budget: string;
  decisions: ExperimentDecisionExplanation[];
};

export type ExperimentHistoryItem = {
  run_id: string;
  experiment_name: string;
  dataset_id: string | null;
  dataset_name: string | null;
  created_time: string;
  status: string;
  task_type: string | null;
  best_model: string | null;
  best_model_display_name?: string | null;
  best_score: number | null;
  metric: string | null;
  control_mode: "ai_auto" | "hybrid" | "expert" | null;
  plan_id: string | null;
  plan_revision: number | null;
  artifact_available: boolean;
  optimization_insight_count: number;
};
export type ExperimentHistoryResponse = {
  items: ExperimentHistoryItem[];
  total: number;
  page: number;
  page_size: number;
};
export type ExperimentNavigationSummary = {
  total: number;
  running: number;
  completed: number;
  failed: number;
  agent: number;
  model_packages: number;
  reproductions: number;
  deployment_validations: number;
};
export type ExperimentTimelineItem = {
  code: string;
  label: string;
  status: "recorded" | "unavailable";
  occurred_at: string | null;
  source: string | null;
};
export type ExperimentHistoryDetail = {
  experiment: ExperimentHistoryItem;
  timeline: ExperimentTimelineItem[];
};
export type ExperimentDesignSnapshot = {
  schema_version: "1.0";
  run_id: string;
  available: boolean;
  read_only: true;
  status: string;
  plan_id: string | null;
  plan_revision: number | null;
  execution_mode: "single_run" | "agent_optimization" | null;
  confirmed_plan: import("./setupV2").ConfirmedSetupPlan | null;
  experiment_plan: ExperimentPlan | null;
  agent_session: AgentSession | null;
  agent_match: "exact_run" | "plan_fallback" | "none";
  limitations: string[];
};
export type ExperimentComparisonValue = {
  field: string;
  label: string;
  experiment_a: unknown;
  experiment_b: unknown;
  changed: boolean;
  source: string;
};
export type ExperimentComparisonResponse = {
  experiment_a: ExperimentHistoryItem;
  experiment_b: ExperimentHistoryItem;
  design_comparison: ExperimentComparisonValue[];
  result_comparison: {
    best_model_a: string | null;
    best_model_b: string | null;
    best_score_a: number | null;
    best_score_b: number | null;
    metric_a: string | null;
    metric_b: string | null;
    score_delta: number | null;
    directly_comparable: boolean;
    cv_std_a: number | null;
    cv_std_b: number | null;
    evaluation_metrics_a: Record<string, number | null>;
    evaluation_metrics_b: Record<string, number | null>;
    ranking_a: Array<Record<string, unknown>>;
    ranking_b: Array<Record<string, unknown>>;
    warning_codes_a: string[];
    warning_codes_b: string[];
  };
  insights: Array<{
    code: string;
    message: string;
    source: "Experiment History";
  }>;
  comparability?: {
    schema_version: "1.0";
    run_a: string;
    run_b: string;
    status: "comparable" | "not_comparable" | "evidence_insufficient";
    checks: Record<string, boolean>;
    reasons: string[];
  } | null;
};

export type ReproducibilityManifest = {
  schema_version: "1.0";
  generated_at: string;
  run_id: string;
  experiment_id: string;
  status: string;
  dataset_id: string | null;
  dataset_name: string | null;
  dataset_sha256: string | null;
  plan_id: string | null;
  plan_revision: number | null;
  control_mode: string | null;
  confirmed_at: string | null;
  experiment_plan: Record<string, unknown> | null;
  field_decisions: Record<string, unknown>;
  compile_feedback: Record<string, unknown> | null;
  result_summary: Record<string, unknown>;
  evaluation_artifact_models: string[];
  runtime_environment: Record<string, string>;
  limitations: string[];
  evidence_status: "complete" | "evidence_insufficient";
  confirmed_plan_sha256: string | null;
  compiled_yaml_sha256: string | null;
  random_seed: number | null;
  split_fingerprint: string | null;
  split_fingerprint_kind: "definition" | "indices" | null;
  model_capability_snapshot: Record<string, unknown>;
  reproduction_of_run_id: string | null;
};
export type ReproductionPreflight = {
  schema_version: "1.0";
  source_run_id: string;
  overall_status:
    "ready" | "confirmation_required" | "blocked" | "evidence_insufficient";
  checks: Array<{
    field: string;
    status: "match" | "changed" | "evidence_insufficient";
    expected: unknown;
    actual: unknown;
    message: string;
  }>;
  limitations: string[];
};
export type LineageGraph = {
  schema_version: "1.0";
  root: { entity_type: string; entity_id: string };
  entities: Array<{
    entity_type: string;
    entity_id: string;
    revision?: string | null;
    content_sha256?: string | null;
  }>;
  edges: Array<{
    edge_id: string;
    source: { entity_type: string; entity_id: string };
    target: { entity_type: string; entity_id: string };
    relation_type: string;
    created_at: string;
    evidence_source?: string | null;
  }>;
  unresolved: Array<Record<string, unknown>>;
};

export type OptimizationInsight = {
  id: string;
  type:
    | "metric_issue"
    | "validation_issue"
    | "model_issue"
    | "stability_issue"
    | "resource_issue";
  severity: "info" | "warning" | "important";
  title: string;
  description: string;
  evidence: string[];
  recommendation: string;
  source: "Experiment History Rule" | "Evaluation Rule";
};

export type AgentGoalObjective = {
  objective_id: string;
  metric: string;
  operator: ">=" | "<=" | "maximize" | "minimize";
  target_value: number | null;
  priority: "required" | "primary" | "secondary";
  tolerance: number;
  aggregation: string;
  reason: string;
};
export type AgentSession = {
  session_id: string;
  session_version: number;
  status: string;
  confirmed_plan_id: string;
  agent_optimization_mode: "rule_based" | "llm_guided";
  llm_provider: string | null;
  llm_model: string | null;
  llm_actions_adopted: number;
  llm_consecutive_failures: number;
  llm_guidance_disabled: boolean;
  goal: {
    goal_id: string;
    revision: number;
    research_purpose: string;
    optimization_template: "performance" | "stability" | "minority" | "deployment" | "custom";
    dataset_ref: {
      dataset_id: string;
      dataset_version: string;
      target: string;
      group: string | null;
    };
    objectives: AgentGoalObjective[];
    constraints?: Array<{
      constraint_id: string;
      type: "data" | "method" | "resource" | "risk";
      field: string;
      operator: string;
      value: unknown;
      hard: boolean;
    }>;
    minimum_primary_delta: number;
  };
  authorization: {
    authorization_id: string;
    approval_policy: string;
    control_mode: string;
    permission_envelope: {
      mutable_fields: string[];
      locked_fields: string[];
      allowed_actions: string[];
      prohibited_actions: string[];
    };
    budget_grant: {
      max_rounds: number;
      max_total_trials: number;
      max_runtime_minutes: number;
      max_consecutive_failures: number;
    };
  };
  baseline_ref: AgentReference | null;
  current_best_ref: AgentReference | null;
  current_round_id: string | null;
  round_ids: string[];
  budget_consumption: {
    rounds_used: number;
    trials_used: number;
    runtime_minutes: number;
    peak_memory_kb: number | null;
    consecutive_failures: number;
  };
  stop_resolution: {
    primary_reason: string;
    secondary_reasons: string[];
    terminal: boolean;
    evidence: string[];
  } | null;
  created_at: string;
  started_at?: string | null;
  ended_at?: string | null;
};
export type AgentReference = {
  reference_id: string;
  round_id: string;
  run_id: string;
  model_id: string;
  metric: string;
  primary_score: number;
  cv_std: number | null;
  resource_metrics?: Record<string, unknown>;
  objective_metrics?: Record<string, unknown>;
  required_objectives_satisfied: boolean;
};
export type AgentRound = {
  round_id: string;
  round_number: number;
  status: string;
  round_objective: string;
  run_id: string | null;
  decision_ids: string[];
  action_ids: string[];
  became_current_best: boolean;
  trials_consumed?: number;
  runtime_minutes?: number;
  end_reason: string | null;
  candidate_ref: AgentReference | null;
  comparison_result: {
    comparable: boolean;
    required_objectives_satisfied?: boolean;
    primary_delta: number | null;
    cv_std_delta?: number | null;
    resource_constraints_satisfied?: boolean;
    promotion_decision: string;
    reasons: string[];
    template: "performance" | "stability" | "minority" | "deployment" | "custom";
    deployment_friendly: boolean;
    guardrails: Array<{ guardrail_id: string; label: string; status: "satisfied" | "violated" | "evidence_missing" | "unsupported"; actual_value: number | null; threshold: number | null; class_label: string | null; reason: string; required: boolean }>;
  } | null;
  llm_guidance: {
    llm_called: boolean; proposal_generated: boolean; proposal_id: string | null; proposal_summary: string[];
    policy_gate_result: { passed: boolean; rejection_reasons: string[] };
    accepted_deltas: Array<Record<string, unknown>>; rejected_deltas: Array<Record<string, unknown>>;
    accepted_delta_count: number; rejected_delta_count: number;
    adopted_by_agent: boolean;
    not_adopted_reason: string | null;
    fallback_reason: string | null;
    rule_fallback: boolean;
    final_decision_source: "rule_based" | "llm_guided" | "rule_fallback";
    candidate_delta?: Record<string, unknown> | null;
  } | null;
};
export type AgentDecision = {
  decision_id: string;
  round_id: string;
  insight_ids: string[];
  decision_type: string;
  reason: string;
  source: "rule_based" | "llm_guided";
};
export type AgentAction = {
  action_id: string;
  decision_id: string;
  round_id: string;
  action_type: string;
  source: "rule_based" | "llm_guided";
  provider: string | null;
  proposal_id: string | null;
  status: string;
  trigger: Record<string, unknown>;
  operations: Array<Record<string, unknown>>;
  estimated_cost: Record<string, unknown>;
  expected_effect: Record<string, unknown>;
  risk_level: string;
  permission_result: Record<string, unknown> | null;
};
export type AgentPlanDelta = {
  operation_type: "expand_model_search_space" | "narrow_model_search_space" | "reduce_model_complexity" | "increase_model_complexity";
  target_model_id: string;
  target_parameter: string;
  before_values: unknown[];
  after_values: unknown[];
  reason: string;
  evidence_sources: string[];
  estimated_trial_increment: number;
  authorization_result: string;
  validator_result: string;
  compiler_result: string;
};
export type AgentTrialAllocationDelta = {
  operation_type: "allocate_model_trials";
  target_model_id: string;
  before_trials: number;
  after_trials: number;
  reason: string;
  evidence_refs: string[];
  previous_rank: number | null;
  previous_score: number | null;
  cv_std: number | null;
  expected_total_trials: number;
  remaining_budget: number;
  available_parameter_combinations: number;
  expected_actual_trials: number;
  quota_limited_by_grid: boolean;
  authorization_result: string;
  validator_result: string;
  compiler_result: string;
};
export type AgentMinorityOptimizationDelta = {
  operation_type: "set_class_weight_policy" | "tune_decision_threshold" | "class_imbalance_strategy_preview";
  target_model_id: string;
  target_class_label: string;
  before: unknown;
  after: unknown;
  reason: string;
  evidence_refs: string[];
  expected_effect: Record<string, unknown>;
  precision_recall_tradeoff: Record<string, unknown>;
  risk_notice: string;
  authorization_result: string;
  validator_result: string;
  compiler_result: string;
};
export type AgentCandidatePlan = {
  candidate_plan_id: string;
  round_id: string;
  action_ids: string[];
  permission_report: Record<string, unknown>;
  constraint_report: Record<string, unknown>;
  plan_deltas: Array<AgentPlanDelta | AgentTrialAllocationDelta | AgentMinorityOptimizationDelta>;
  plan: ExperimentPlan;
};
export type AgentLineageEvent = {
  lineage_event_id: string;
  round_id: string | null;
  event_type: string;
  entity_type: string;
  entity_id: string;
  timestamp: string;
  actor_type: string;
  reason_code: string;
  reason: string;
  evidence_refs: string[];
};
export type AgentSessionDetail = {
  session: AgentSession;
  rounds: AgentRound[];
  decisions: AgentDecision[];
  actions: AgentAction[];
  candidate_plans: AgentCandidatePlan[];
  executable_plans: Array<Record<string, unknown>>;
  lineage: AgentLineageEvent[];
  pareto_summary?: Array<{ category: "performance" | "stability" | "deployment" | "minority"; label: string; status: "available" | "evidence_missing"; round_id: string | null; run_id: string | null; model_id: string | null; value: number | null; reason: string }>;
};
export type AgentDryRunResponse = {
  session: AgentSession;
  round: AgentRound;
  decision: AgentDecision;
  action: AgentAction;
  candidate_plan: AgentCandidatePlan;
};

export type SettingsPreview = {
  agent_mode: "auto" | "rule" | "llm";
  provider: "rule_based" | "openai_compatible" | "anthropic" | "ollama";
  base_url: string;
  api_key: string;
  model: string;
  temperature: number;
  timeout: number;
};

export type WorkspaceCategoryUsage = {
  category:
    "uploads" | "plans" | "experiments" | "agent" | "exports" | "temporary";
  file_count: number;
  size_bytes: number;
};
export type WorkspaceInventory = {
  generated_at: string;
  total_file_count: number;
  total_size_bytes: number;
  categories: WorkspaceCategoryUsage[];
  retention_policy: string;
};
export type WorkspaceCleanupPlan = {
  cleanup_id: string;
  created_at: string;
  expires_at: string;
  candidates: Array<{
    category: WorkspaceCategoryUsage["category"];
    relative_path: string;
    size_bytes: number;
    protected: boolean;
    reason: string;
  }>;
  deletable_file_count: number;
  deletable_size_bytes: number;
};
export type WorkspaceCleanupResult = {
  cleanup_id: string;
  deleted_file_count: number;
  deleted_size_bytes: number;
  skipped_file_count: number;
};
export type ModelExportRecord = {
  schema_version: string;
  export_id: string;
  package_id: string | null;
  run_id: string;
  model_id: string;
  status: string;
  package_type: string;
  file_name: string;
  file_size_kb: number;
  checksum: string;
  manifest_summary: string;
  evidence_level: string;
  created_at: string;
  error: string | null;
  error_message: string | null;
};
export type ModelPackageManifest = {
  schema_version: "1.0";
  package_id: string;
  created_at: string;
  source_run_id: string;
  source_plan_id: string | null;
  source_dataset_sha256: string | null;
  model_id: string;
  model_name: string | null;
  model_format: "python_pickle";
  features: Array<{ name: string; dtype: string; required: boolean }>;
  target_name: string;
  label_mapping: Record<string, unknown>;
  best_params: Record<string, unknown>;
  metric_summary: Record<string, number | null>;
  metric: string | null;
  score: number | null;
  preprocessing_summary: Record<string, unknown>;
  validation_strategy: string | null;
  model_file_checksum: string | null;
  package_checksum: string | null;
  generator_version: string;
  runtime_environment: Record<string, string>;
  files: Array<{ path: string; size_bytes: number; sha256: string }>;
  load_validation_status: "pending" | "passed" | "failed";
  limitations: string[];
};
export type DeploymentValidationArtifact = {
  schema_version: "1.0";
  artifact_id: string;
  created_at: string;
  export_id: string;
  flash: {
    status: string;
    value: number | null;
    unit: string | null;
    method: string | null;
    assumptions: string[];
  };
  host_inference: {
    status: string;
    batch_size: number;
    warmup_runs: number;
    repetitions: number;
    latency_ms_p50: number | null;
    latency_ms_p95: number | null;
    latency_ms_p99: number | null;
    throughput_per_second: number | null;
    host_environment: Record<string, string>;
  };
  ram: {
    status: string;
    value: number | null;
    unit: string | null;
    method: string | null;
    assumptions: string[];
  };
  target_device: { status: string; assumptions: string[] };
  package_load_valid: boolean;
  input_schema_valid: boolean;
  output_valid: boolean;
  limitations: string[];
};
export type ExperimentIntelligenceReport = {
  schema_version: "1.0";
  report_id: string;
  created_at: string;
  rule_set_version: string;
  source_run_id: string;
  baseline_run_id: string | null;
  comparability: ExperimentComparisonResponse["comparability"];
  statements: Array<{
    statement_id: string;
    kind: "observation" | "inference" | "recommendation";
    code: string;
    message: string;
    severity: "info" | "warning" | "critical";
    evidence: Array<{
      source: { entity_type: string; entity_id: string };
      field: string | null;
      value?: unknown;
    }>;
    auto_execute: false;
  }>;
  deployment_readiness: string | null;
  limitations: string[];
};
export type LLMSettings = {
  provider_type: "openai_compatible" | "ollama" | "deepseek_glm" | "disabled";
  base_url: string;
  model: string;
  api_key_configured: boolean;
  timeout_seconds: number;
  enabled: boolean;
  privacy_mode: boolean;
  last_connection_status: "untested" | "available" | "unavailable";
  last_connection_error: string | null;
  updated_at: string;
  effective_mode: "rule" | "llm" | "rule_fallback";
  agent_optimization_mode: "rule_based" | "llm_guided";
  agent_mode_effective: "rule_based" | "llm_guided" | "rule_fallback";
};
export type AlgorithmReportManifest = {
  schema_version: "1.0";
  report_id: string;
  run_id: string;
  generated_at: string;
  generated_by: "rule" | "llm_draft";
  report_format: "html" | "markdown" | "json";
  content_sections?: {
    basic?: { run_id?: string; experiment_name?: string; schema_version?: string; report_id?: string; generated_at?: string };
    experiment?: Record<string, unknown>;
    leaderboard?: {
      best_model?: string | null;
      rows?: Array<{ rank?: number; model_id?: string; model_name?: string; metric?: string; score?: number | null; fit_time_sec?: number | null; is_best?: boolean }>;
    };
    best_model_evaluation?: { status?: string; model_id?: string | null; model_name?: string; task_type?: string; primary_metric?: string; prediction_coverage?: { original_count?: number; predicted_count?: number }; warnings?: Array<{ code?: string; message?: string; severity?: string }> };
    evidence_completeness?: { overall_status?: string; items?: Array<{ label?: string; status?: string }>; limitations?: string[] };
    limitations?: string[];
    [key: string]: unknown;
  };
  limitations: string[];
  checksum: string;
  file_path: string;
  file_size_bytes: number;
};
export type DeploymentCodePreview = {
  schema_version: "1.0";
  preview_id: string;
  export_id: string;
  package_id: string;
  run_id: string;
  generated_at: string;
  target_language: "python" | "c-interface" | "both";
  preview_type: "deployment_code_preview";
  files: Array<{ path: string; size_bytes: number; sha256: string }>;
  limitations: string[];
  warnings: string[];
  source_manifest_checksum: string;
  generator_version: string;
};
export type AdvisorChange = {
  change_id: string;
  delta_type: string;
  field: string;
  operation: string;
  proposed_value: unknown;
  reason: string;
  evidence: string[];
  estimated_trial_delta: number;
  requires_reauthorization: boolean;
  executable: false;
};
export type ExperimentSuggestion = {
  schema_version: "1.0";
  proposal_id: string;
  suggestion_id: string;
  source_run_id: string;
  source_agent_session_id: string | null;
  provider: string;
  model: string;
  created_at: string;
  input_summary_hash: string;
  llm_usage: Record<string, unknown>;
  safety_mode: "summary_only_human_gated";
  observations: Array<{
    kind: "observed_fact" | "inferred_issue" | "recommendation";
    message: string;
    evidence: string[];
  }>;
  risks: string[];
  proposed_deltas: AdvisorChange[];
  proposed_changes: AdvisorChange[];
  expected_benefits: string[];
  expected_costs: string[];
  validation_required: string[];
  forbidden_changes_detected: string[];
  evidence_references: Array<{
    source: string;
    field: string | null;
    summary: string;
  }>;
  evidence_refs: ExperimentSuggestion["evidence_references"];
  limitations: string[];
  policy_gate_result: {
    passed: boolean;
    rule_version: "proposal-policy-v1";
    checked_rules: string[];
    rejection_reasons: string[];
  };
  validation_status: "policy_passed" | "policy_rejected" | "candidate_validated" | "candidate_validation_failed";
  status: "draft" | "rejected" | "converted" | "auto_adopted" | "abandoned";
  can_create_draft: boolean;
  adopted_by_agent: boolean;
  fallback_reason: string | null;
};
export type AdvisorCandidateDraft = {
  proposal_id: string;
  suggestion_id: string;
  source_run_id: string;
  source_plan_id: string;
  original_plan: Record<string, unknown>;
  applied_changes: AdvisorChange[];
  reasons: string[];
  evidence_references: ExperimentSuggestion["evidence_references"];
  risks: string[];
  requires_reauthorization: boolean;
  validation_chain: string[];
  dataset: DatasetSummary;
  review: import("./setupV2").AIReview;
  preview: import("./setupV2").PlanPreviewV2;
  next_step: "plan_preview";
  executable: false;
};
