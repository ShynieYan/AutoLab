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
  planner_source: PlannerPreview["planner_source"] | ExperimentPlan["planner_source"];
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
  reason_code: "unsupported_by_engine" | "unsupported_for_task" | "dependency_missing" | "resource_guard" | "compiler_policy";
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
  recommendation: "save_model" | "accept_with_warning" | "optimize" | "review_risk" | "no_valid_model";
  reasons: Array<{ code: string; message: string }>;
  warnings: Array<{ code: string; severity: "info" | "warning" | "critical"; message: string }>;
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
  positive_label_source: "user" | "conventional_boolean" | "conventional_numeric_one" | "unavailable";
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

export type EvaluationArtifact = {
  schema_version: "1.0";
  detail_level: "light" | "full";
  model_id: string;
  trial_id: number | string | null;
  task_type: "binary_classification" | "multiclass_classification" | "regression";
  validation_strategy: string;
  primary_metric: string;
  prediction_coverage: PredictionCoverage;
  scalar_metrics: Record<string, number | null>;
  classification: ClassificationEvaluation | null;
  regression: RegressionEvaluation | null;
  warnings: EvaluationWarning[];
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
  run: { run_id: string; experiment_id: string; status: "QUEUED" | "RUNNING" | "COMPLETED" | "FAILED"; error?: string | null; presentation?: ResultPresentationContext | null };
  result: ExperimentRunResult;
  analysis: AnalysisReport;
  evaluation_summary?: EvaluationSummary | null;
  experiment_source?: ExperimentSourceSummary | null;
  model_display_names?: Record<string, string>;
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
  source: "confirmed_plan" | "experiment_plan" | "run_metadata" | "legacy_result";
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
  run_id: string; experiment_name: string; dataset_id: string | null; dataset_name: string | null;
  created_time: string; status: string; task_type: string | null; best_model: string | null;
  best_model_display_name?: string | null;
  best_score: number | null; metric: string | null; control_mode: "ai_auto" | "hybrid" | "expert" | null;
  plan_id: string | null; plan_revision: number | null; artifact_available: boolean; optimization_insight_count: number;
};
export type ExperimentHistoryResponse = { items: ExperimentHistoryItem[]; total: number; page: number; page_size: number };
export type ExperimentTimelineItem = { code: string; label: string; status: "recorded" | "unavailable"; occurred_at: string | null; source: string | null };
export type ExperimentHistoryDetail = { experiment: ExperimentHistoryItem; timeline: ExperimentTimelineItem[] };
export type ExperimentComparisonValue = { field: string; label: string; experiment_a: unknown; experiment_b: unknown; changed: boolean; source: string };
export type ExperimentComparisonResponse = {
  experiment_a: ExperimentHistoryItem; experiment_b: ExperimentHistoryItem;
  design_comparison: ExperimentComparisonValue[];
  result_comparison: {
    best_model_a: string | null; best_model_b: string | null; best_score_a: number | null; best_score_b: number | null;
    metric_a: string | null; metric_b: string | null; score_delta: number | null; directly_comparable: boolean;
    cv_std_a: number | null; cv_std_b: number | null;
    evaluation_metrics_a: Record<string, number | null>; evaluation_metrics_b: Record<string, number | null>;
    ranking_a: Array<Record<string, unknown>>; ranking_b: Array<Record<string, unknown>>;
    warning_codes_a: string[]; warning_codes_b: string[];
  };
  insights: Array<{ code: string; message: string; source: "Experiment History" }>;
};

export type ReproducibilityManifest = {
  schema_version: "1.0"; generated_at: string; run_id: string; experiment_id: string; status: string;
  dataset_id: string | null; dataset_name: string | null; dataset_sha256: string | null;
  plan_id: string | null; plan_revision: number | null; control_mode: string | null; confirmed_at: string | null;
  experiment_plan: Record<string, unknown> | null; field_decisions: Record<string, unknown>;
  compile_feedback: Record<string, unknown> | null; result_summary: Record<string, unknown>;
  evaluation_artifact_models: string[]; runtime_environment: Record<string, string>; limitations: string[];
};

export type OptimizationInsight = {
  id: string;
  type: "metric_issue" | "validation_issue" | "model_issue" | "stability_issue" | "resource_issue";
  severity: "info" | "warning" | "important";
  title: string;
  description: string;
  evidence: string[];
  recommendation: string;
  source: "Experiment History Rule" | "Evaluation Rule";
};

export type AgentGoalObjective = { objective_id: string; metric: string; operator: ">=" | "<=" | "maximize" | "minimize"; target_value: number | null; priority: "required" | "primary" | "secondary"; tolerance: number; aggregation: string; reason: string };
export type AgentSession = {
  session_id: string; session_version: number; status: string; confirmed_plan_id: string;
  goal: { goal_id: string; revision: number; research_purpose: string; dataset_ref: { dataset_id: string; dataset_version: string; target: string; group: string | null }; objectives: AgentGoalObjective[]; minimum_primary_delta: number };
  authorization: { authorization_id: string; approval_policy: string; control_mode: string; permission_envelope: { mutable_fields: string[]; locked_fields: string[]; allowed_actions: string[]; prohibited_actions: string[] }; budget_grant: { max_rounds: number; max_total_trials: number; max_runtime_minutes: number; max_consecutive_failures: number } };
  baseline_ref: AgentReference | null; current_best_ref: AgentReference | null; current_round_id: string | null; round_ids: string[];
  budget_consumption: { rounds_used: number; trials_used: number; runtime_minutes: number; peak_memory_kb: number | null; consecutive_failures: number };
  stop_resolution: { primary_reason: string; secondary_reasons: string[]; terminal: boolean; evidence: string[] } | null;
  started_at?: string | null; ended_at?: string | null;
};
export type AgentReference = { reference_id: string; round_id: string; run_id: string; model_id: string; metric: string; primary_score: number; cv_std: number | null; required_objectives_satisfied: boolean };
export type AgentRound = { round_id: string; round_number: number; status: string; round_objective: string; run_id: string | null; decision_ids: string[]; action_ids: string[]; became_current_best: boolean; end_reason: string | null; candidate_ref: AgentReference | null; comparison_result: { comparable: boolean; primary_delta: number | null; promotion_decision: string; reasons: string[] } | null };
export type AgentDecision = { decision_id: string; round_id: string; insight_ids: string[]; decision_type: string; reason: string; source: "rule_based" };
export type AgentAction = { action_id: string; decision_id: string; round_id: string; action_type: string; status: string; trigger: Record<string, unknown>; operations: Array<Record<string, unknown>>; estimated_cost: Record<string, unknown>; expected_effect: Record<string, unknown>; risk_level: string; permission_result: Record<string, unknown> | null };
export type AgentCandidatePlan = { candidate_plan_id: string; round_id: string; action_ids: string[]; permission_report: Record<string, unknown>; constraint_report: Record<string, unknown>; plan: ExperimentPlan };
export type AgentLineageEvent = { lineage_event_id: string; round_id: string | null; event_type: string; entity_type: string; entity_id: string; timestamp: string; actor_type: string; reason_code: string; reason: string; evidence_refs: string[] };
export type AgentSessionDetail = { session: AgentSession; rounds: AgentRound[]; decisions: AgentDecision[]; actions: AgentAction[]; candidate_plans: AgentCandidatePlan[]; executable_plans: Array<Record<string, unknown>>; lineage: AgentLineageEvent[] };
export type AgentDryRunResponse = { session: AgentSession; round: AgentRound; decision: AgentDecision; action: AgentAction; candidate_plan: AgentCandidatePlan };

export type SettingsPreview = {
  agent_mode: "auto" | "rule" | "llm";
  provider: "rule_based" | "openai_compatible" | "anthropic" | "ollama";
  base_url: string;
  api_key: string;
  model: string;
  temperature: number;
  timeout: number;
};
