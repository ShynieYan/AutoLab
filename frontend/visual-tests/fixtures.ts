export const visualRunId = "visual-run-20260819";

const reason = (code: string, message: string) => ({ code, message });
const decision = (value: unknown, displayValue: string, message: string) => ({
  value,
  display_value: displayValue,
  source: "user",
  locked: true,
  reason: message,
});

export const experimentPlan = {
  schema_version: "2.0",
  planner_source: "rule_based",
  experiment_name: "视觉回归_超长分类实验名称_20260819",
  dataset_id: "dataset-visual-001",
  filename: "visual_regression_long_dataset_name_20260819.csv",
  rows: 240,
  columns: 9,
  trial_budget: "standard",
  target_column: "target",
  feature_columns: ["age", "income", "region", "device_type", "visit_count", "score"],
  group_column: null,
  task: { task_type: "classification", subtype: "binary", reasons: [reason("target_type", "目标字段包含两个类别。") ] },
  metric: { primary: "macro_f1", reasons: [reason("balanced", "类别分布不均衡，采用宏平均 F1。") ] },
  validation: { strategy: "stratified_k_fold", group_column: null, folds: 5, reasons: [reason("stable", "使用分层交叉验证保持类别比例。") ] },
  models: {
    included: [
      { id: "logistic_regression", display_name: "逻辑回归分类器", reasons: [reason("baseline", "稳定基线模型。") ] },
      { id: "random_forest", display_name: "随机森林分类器", reasons: [reason("nonlinear", "覆盖非线性关系。") ] },
      { id: "gradient_boosting", display_name: "梯度提升分类器", reasons: [reason("performance", "补充高性能候选。") ] },
    ],
    excluded: [],
  },
  resource_constraints: { flash_limit_enabled: true, flash_limit_kb: 1024, ram_limit_enabled: false, ram_limit_kb: null },
  warnings: [],
  reasons: [reason("visual_fixture", "固定视觉回归数据。")],
  yaml_preview: "experiment_name: visual-regression\nmetric: macro_f1\nvalidation: stratified_k_fold",
};

const decisions = {
  target: decision("target", "target", "用户确认目标字段。"),
  group: decision(null, "不使用分组字段", "用户选择不使用分组字段。"),
  features: decision(experimentPlan.feature_columns, "6 个特征", "用户确认特征范围。"),
  metric: decision("macro_f1", "宏平均 F1", "用户确认评价指标。"),
  validation: decision("stratified_k_fold", "分层 K 折交叉验证", "用户确认验证方式。"),
  models: decision(experimentPlan.models.included.map((item) => item.id), "3 个模型", "用户确认模型范围。"),
  search_budget: decision("standard", "标准", "用户确认搜索预算。"),
  resource_constraints: decision(experimentPlan.resource_constraints, "Flash 1024 KB", "用户确认资源约束。"),
};

const capabilityCheck = {
  overall_status: "supported",
  can_confirm: true,
  checked_at: "2026-08-19T09:00:00+08:00",
  items: [],
};

const control = {
  mode: "hybrid",
  optimization_enabled: false,
  metric_constraint: { source: "user", locked: true },
  validation_constraint: { source: "user", locked: true },
  model_constraint: { source: "user", locked: true },
  search_constraint: { source: "user", locked: true },
};

export const confirmedPlan = {
  plan_id: "plan-visual-001",
  revision: 1,
  dataset_id: experimentPlan.dataset_id,
  experiment_control: control,
  field_decisions: decisions,
  experiment_plan: experimentPlan,
  confirmed_at: "2026-08-19T09:05:00+08:00",
  review_completed_at: "2026-08-19T08:58:00+08:00",
  plan_generated_at: "2026-08-19T09:02:00+08:00",
  confirmed_by: "visual-regression",
  status: "completed",
  capability_check: capabilityCheck,
};

export const setupSessionFixture = {
  dataset: {
    dataset_id: experimentPlan.dataset_id,
    filename: experimentPlan.filename,
    format: "csv",
    rows: experimentPlan.rows,
    columns: experimentPlan.columns,
    preview: [],
    column_summaries: experimentPlan.feature_columns.concat("target").map((name) => ({ name, dtype: name === "target" ? "string" : "float64", missing_count: 0, missing_rate: 0, unique_count: name === "target" ? 2 : 180 })),
    target_candidates: ["target"],
    group_candidates: [],
  },
  aiReview: {
    schema_version: "2.0",
    dataset_id: experimentPlan.dataset_id,
    dataset_facts: { task_type: "binary_classification", task_type_label: "二分类", target_column: "target", sample_count: 240, feature_count: 6, missing_rate: 0, target_distribution: [{ label: "0", count: 180, ratio: 0.75 }, { label: "1", count: 60, ratio: 0.25 }] },
    risks: [],
    questions: [],
    configuration_options: { metrics: [], validations: [], models: [], search_budgets: [] },
    source: "rule_based",
    reviewed_at: "2026-08-19T08:58:00+08:00",
  },
  semanticConfirmation: { target: decisions.target, group: decisions.group },
  controlMode: "hybrid",
  fieldDecisions: decisions,
  planPreview: {
    schema_version: "2.0",
    dataset_id: experimentPlan.dataset_id,
    source: "rule_based",
    control_mode: "hybrid",
    task_type: decision("classification", "分类", "根据目标字段推断。"),
    decisions,
    plan: experimentPlan,
    constraint_valid: true,
    issues: [],
    risks: [],
    plan_id: "plan-visual-001",
    revision: 1,
    status: "completed",
    capability_check: capabilityCheck,
  },
  planId: "plan-visual-001",
  planRevision: 1,
  planStatus: "completed",
  capabilityCheck,
  confirmedPlan,
  confirmedPlanId: "plan-visual-001",
  runId: visualRunId,
  executionStatus: "completed",
  confirmationStatus: "confirmed",
  currentStage: "confirmation",
  executionMode: "single_run",
  agentOptimizationDraft: { template: "performance", strength: "standard", targetValue: null, maxRounds: 3, maxTotalTrials: 100, maxRuntimeMinutes: 120, considerModelSize: true, considerStability: true, mutableFields: ["models", "search_space", "trial_allocation", "model_complexity"], authorizationConfirmed: true },
};

export const runStatusFixture = {
  run_id: visualRunId,
  experiment_id: experimentPlan.experiment_name,
  status: "completed",
  current_stage: "result_ready",
  current_model: "random_forest",
  completed_models: ["logistic_regression", "random_forest", "gradient_boosting"],
  failed_models: [],
  log_lines: ["数据预处理完成", "三个候选模型训练完成", "实验结果已保存"],
  plan_id: "plan-visual-001",
  plan_revision: 1,
  control_mode: "hybrid",
  confirmed_at: "2026-08-19T09:05:00+08:00",
};

export const runningRunStatusFixture = {
  ...runStatusFixture,
  status: "running",
  current_stage: "model_training",
  current_model: "extremely_long_model_identifier_for_runtime_layout_validation",
  completed_models: ["logistic_regression"],
  failed_models: [],
  log_lines: [],
};

export const failedRunStatusFixture = {
  ...runStatusFixture,
  status: "failed",
  current_stage: "unexpected_runtime_stage",
  current_model: "extremely_long_model_identifier_for_failure_layout_validation",
  completed_models: ["logistic_regression"],
  failed_models: ["random_forest", "gradient_boosting"],
  log_lines: ["模型训练未完成：后端返回的原始失败信息用于验证长文本换行，不推断额外原因。"],
};

const agentReference = (round: number, score: number) => ({
  reference_id: `agent-reference-${round}`,
  round_id: `agent-round-${round}`,
  run_id: `agent-run-${round}`,
  model_id: round === 1 ? "random_forest" : "gradient_boosting",
  metric: "macro_f1",
  primary_score: score,
  cv_std: round === 1 ? 0.031 : 0.019,
  resource_metrics: {},
  objective_metrics: {},
  required_objectives_satisfied: round === 2,
});

export const agentSessionId = "visual-agent-session";
export const agentSessionFixture = {
  session: {
    session_id: agentSessionId,
    session_version: 4,
    status: "completed",
    confirmed_plan_id: confirmedPlan.plan_id,
    agent_optimization_mode: "llm_guided",
    llm_provider: "deepseek_glm",
    llm_model: "deepseek-v4-flash",
    llm_actions_adopted: 1,
    llm_consecutive_failures: 0,
    llm_guidance_disabled: false,
    goal: {
      goal_id: "visual-goal",
      revision: 1,
      research_purpose: "验证多轮自动优化运行工作台",
      optimization_template: "performance",
      dataset_ref: { dataset_id: experimentPlan.dataset_id, dataset_version: "1", target: "target", group: null },
      objectives: [{ objective_id: "macro-f1", metric: "macro_f1", operator: ">=", target_value: 0.84, priority: "primary", tolerance: 0, aggregation: "mean", reason: "验收目标" }],
      constraints: [],
      minimum_primary_delta: 0.005,
    },
    authorization: {
      authorization_id: "visual-authorization",
      approval_policy: "confirmed",
      control_mode: "hybrid",
      permission_envelope: { mutable_fields: ["models", "search_space"], locked_fields: ["target", "metric", "validation"], allowed_actions: ["establish_baseline", "expand_model_candidates"], prohibited_actions: [] },
      budget_grant: { max_rounds: 3, max_total_trials: 100, max_runtime_minutes: 120, max_consecutive_failures: 2 },
    },
    baseline_ref: agentReference(1, 0.8124),
    current_best_ref: agentReference(2, 0.8516),
    current_round_id: "agent-round-2",
    round_ids: ["agent-round-1", "agent-round-2"],
    budget_consumption: { rounds_used: 2, trials_used: 64, runtime_minutes: 18.4, peak_memory_kb: null, consecutive_failures: 0 },
    stop_resolution: { primary_reason: "goal_achieved", secondary_reasons: [], terminal: true, evidence: ["target=0.84", "actual=0.8516"] },
    created_at: "2026-08-19T09:00:00+08:00",
    started_at: "2026-08-19T09:01:00+08:00",
    ended_at: "2026-08-19T09:19:24+08:00",
  },
  rounds: [
    { round_id: "agent-round-1", round_number: 1, status: "completed", round_objective: "建立基线", run_id: "agent-run-1", decision_ids: [], action_ids: [], became_current_best: true, trials_consumed: 30, runtime_minutes: 8.1, end_reason: "candidate_promoted", candidate_ref: agentReference(1, 0.8124), comparison_result: null, llm_guidance: null },
    { round_id: "agent-round-2", round_number: 2, status: "completed", round_objective: "提升宏平均 F1 并降低波动", run_id: "agent-run-2", decision_ids: [], action_ids: [], became_current_best: true, trials_consumed: 34, runtime_minutes: 10.3, end_reason: "goal_achieved", candidate_ref: agentReference(2, 0.8516), comparison_result: null, llm_guidance: { llm_called: true, proposal_generated: true, proposal_id: "visual-proposal", proposal_summary: ["扩大梯度提升模型搜索范围"], policy_gate_result: { passed: true, rejection_reasons: [] }, accepted_deltas: [{ action_type: "expand_model_search_space" }], rejected_deltas: [], accepted_delta_count: 1, rejected_delta_count: 0, adopted_by_agent: true, not_adopted_reason: null, fallback_reason: null, rule_fallback: false, final_decision_source: "llm_guided", candidate_delta: null } },
  ],
  decisions: [],
  actions: [],
  candidate_plans: [],
  executable_plans: [],
  lineage: [],
  pareto_summary: [],
};

export const resultFixture = {
  status: "completed",
  experiment_id: experimentPlan.experiment_name,
  best_model: "random_forest",
  ranking: [
    { rank: 1, model_id: "random_forest", score: 0.8421, metric: "macro_f1", best_params: { n_estimators: 160, max_depth: 8 }, fit_time_sec: 2.31 },
    { rank: 2, model_id: "gradient_boosting", score: 0.8214, metric: "macro_f1", best_params: { n_estimators: 120 }, fit_time_sec: 2.76 },
    { rank: 3, model_id: "logistic_regression", score: 0.7862, metric: "macro_f1", best_params: { C: 1 }, fit_time_sec: 0.42 },
  ],
  metrics: {
    _validation: { strategy: "stratified_k_fold", fold_count: 5, warnings: [] },
    random_forest: { best_fold_scores: [0.824, 0.851, 0.838, 0.856, 0.842], flash_kb: 384 },
    gradient_boosting: { best_fold_scores: [0.801, 0.829, 0.816, 0.834, 0.827], flash_kb: 216 },
    logistic_regression: { best_fold_scores: [0.774, 0.792, 0.781, 0.803, 0.781], flash_kb: 18 },
  },
  failed_models: [],
  logs: runStatusFixture.log_lines,
};

const binaryLabels = ["无需人工复核_超长类别名称", "建议人工复核_超长类别名称"];
const binaryClassMetrics = [
  { label: binaryLabels[0], precision: 0.86, recall: 0.89, f1: 0.875, support: 152 },
  { label: binaryLabels[1], precision: 0.78, recall: 0.73, f1: 0.754, support: 88 },
];

export const evaluationArtifactFixture = {
  available: true,
  run_id: visualRunId,
  model_id: "random_forest",
  reason: null,
  artifact: {
    schema_version: "1.1",
    detail_level: "full",
    model_id: "random_forest",
    trial_id: 17,
    task_type: "binary_classification",
    validation_strategy: "stratified_k_fold",
    primary_metric: "macro_f1",
    prediction_coverage: { original_count: 240, predicted_count: 240, missing_count: 0, duplicate_count: 0, complete_oof: true },
    scalar_metrics: { accuracy: 0.8333, precision: 0.78, recall: 0.73, f1: 0.754, macro_f1: 0.8145, roc_auc: 0.8912, pr_auc: 0.8476 },
    classification: {
      labels: binaryLabels,
      positive_label: binaryLabels[1],
      positive_label_source: "user",
      confusion_matrix: { labels: binaryLabels, matrix: [[135, 17], [24, 64]], normalized_matrix: [[0.8882, 0.1118], [0.2727, 0.7273]] },
      class_metrics: binaryClassMetrics,
      accuracy: 0.8333,
      precision: 0.78,
      recall: 0.73,
      f1: 0.754,
      macro_precision: 0.82,
      macro_recall: 0.81,
      macro_f1: 0.8145,
      weighted_f1: 0.831,
      roc_auc: 0.8912,
      pr_auc: 0.8476,
      roc_curve: { curve_type: "roc", x: [0, 0.08, 0.19, 0.36, 1], y: [0, 0.49, 0.73, 0.91, 1], thresholds: [1, 0.82, 0.61, 0.39, 0], auc: 0.8912, source: "predict_proba", positive_label: binaryLabels[1] },
      precision_recall_curve: { curve_type: "precision_recall", x: [0, 0.24, 0.51, 0.73, 1], y: [1, 0.93, 0.86, 0.78, 0.37], thresholds: [0.91, 0.74, 0.58, 0.4], auc: 0.8476, source: "predict_proba", positive_label: binaryLabels[1] },
      score_source: "predict_proba",
      score_unavailable_reason: null,
    },
    regression: null,
    residual_summary: null,
    fold_stability: { metric: "macro_f1", scores: [0.824, 0.851, 0.838, 0.856, 0.842], mean: 0.8422, std: 0.0112, minimum: 0.824, maximum: 0.856, fold_count: 5, status: "available", unavailable_reason: null },
    resources: { fit_time_sec: 2.31, serialized_size_kb: 384, size_measurement: "serialized_deployment_bundle" },
    best_params: { n_estimators: 160, max_depth: 8 },
    learning_curve: {
      status: "available", metric: "macro_f1", metric_direction: "maximize", validation_strategy: "stratified_k_fold", random_seed: 42, diagnostic_time_sec: 1.82, missing_reasons: [], unavailable_reason: null,
      requested_fractions: [0.2, 0.4, 0.6, 0.8, 1],
      points: [
        { train_fraction: 0.2, train_size: 38, train_score: 0.94, validation_score: 0.72, train_score_std: 0.02, validation_score_std: 0.04, successful_folds: 5 },
        { train_fraction: 0.4, train_size: 77, train_score: 0.92, validation_score: 0.77, train_score_std: 0.02, validation_score_std: 0.03, successful_folds: 5 },
        { train_fraction: 0.6, train_size: 115, train_score: 0.91, validation_score: 0.80, train_score_std: 0.01, validation_score_std: 0.02, successful_folds: 5 },
        { train_fraction: 0.8, train_size: 154, train_score: 0.90, validation_score: 0.825, train_score_std: 0.01, validation_score_std: 0.02, successful_folds: 5 },
        { train_fraction: 1, train_size: 192, train_score: 0.895, validation_score: 0.842, train_score_std: 0.01, validation_score_std: 0.011, successful_folds: 5 },
      ],
    },
    permutation_importance: {
      status: "available", metric: "macro_f1", metric_direction: "maximize", n_repeats: 3, random_seed: 42, evaluated_folds: 5, evaluated_sample_count: 240, diagnostic_time_sec: 0.64, feature_limit: 100, truncated: false, unavailable_reason: null,
      limitations: ["排列特征重要性表示打乱该字段后模型性能的变化，不代表因果关系；高度相关字段可能分摊重要性。"],
      items: Array.from({ length: 18 }, (_, index) => ({ rank: index + 1, feature_name: `visual_feature_${String(index + 1).padStart(2, "0")}_长字段名称`, importance_mean: Math.max(0.002, 0.18 - index * 0.009), importance_std: 0.004 + index * 0.0005 })),
    },
    warnings: [],
  },
};

const manyLabels = Array.from({ length: 12 }, (_, index) => `类别_${String(index + 1).padStart(2, "0")}_长名称验证`);
export const largeEvaluationArtifactFixture = {
  ...evaluationArtifactFixture,
  model_id: "gradient_boosting",
  artifact: {
    ...evaluationArtifactFixture.artifact,
    model_id: "gradient_boosting",
    task_type: "multiclass_classification",
    scalar_metrics: { accuracy: 0.79, macro_precision: 0.77, macro_recall: 0.75, macro_f1: 0.76, weighted_f1: 0.78 },
    classification: {
      ...evaluationArtifactFixture.artifact.classification,
      labels: manyLabels,
      positive_label: null,
      positive_label_source: "unavailable",
      confusion_matrix: {
        labels: manyLabels,
        matrix: manyLabels.map((_, row) => manyLabels.map((__, column) => row === column ? 18 + row : Math.abs(row - column) === 1 ? 2 : 0)),
        normalized_matrix: null,
      },
      class_metrics: manyLabels.map((label, index) => ({ label, precision: 0.71 + index / 100, recall: 0.69 + index / 100, f1: 0.7 + index / 100, support: 18 + index })),
      roc_curve: null,
      precision_recall_curve: null,
      score_source: "unavailable",
      score_unavailable_reason: "多分类曲线未生成。",
    },
    learning_curve: null,
    permutation_importance: null,
    warnings: [{ code: "MULTICLASS_CURVES_DEFERRED", message: "多分类曲线暂未生成。", severity: "info" }],
  },
};

export const summaryFixture = {
  run: {
    run_id: visualRunId,
    experiment_id: experimentPlan.experiment_name,
    status: "COMPLETED",
    error: null,
    presentation: {
      experiment_name: experimentPlan.experiment_name,
      dataset_id: experimentPlan.dataset_id,
      dataset_name: experimentPlan.filename,
      task_type: "classification",
      target: "target",
      group: null,
      metric: "macro_f1",
      validation: "stratified_k_fold",
      model_ids: experimentPlan.models.included.map((item) => item.id),
      search_budget: "standard",
      resource_constraints: experimentPlan.resource_constraints,
      plan_available: true,
      source: "confirmed_plan",
      missing_fields: [],
    },
  },
  result: resultFixture,
  analysis: { schema_version: "1.0", experiment_id: experimentPlan.experiment_name, run_id: visualRunId, round_id: 1, best_model: "random_forest", primary_metric: "macro_f1", metric_direction: "maximize", score: 0.8421, recommendation: "save_model", reasons: [reason("best_score", "随机森林取得当前最佳结果。")], warnings: [], summary: "随机森林在宏平均 F1 上表现最佳。" },
  evaluation_summary: {
    available: true,
    best_model_id: "random_forest",
    models: [{ model_id: "random_forest", available: true, detail_level: "full", task_type: "binary_classification", scalar_metrics: evaluationArtifactFixture.artifact.scalar_metrics, prediction_coverage: evaluationArtifactFixture.artifact.prediction_coverage, warning_codes: [], confusion_matrix: evaluationArtifactFixture.artifact.classification.confusion_matrix, confusion_matrix_available_in_detail: true }],
    generation_failure_count: 0,
    store_failure_count: 0,
    unavailable_reason: null,
  },
  experiment_source: null,
  model_display_names: { logistic_regression: "逻辑回归分类器", random_forest: "随机森林分类器", gradient_boosting: "梯度提升分类器" },
  model_comparison: {
    schema_version: "1.1", run_id: visualRunId, task_type: "classification", primary_metric: "macro_f1", metric_direction: "maximize", best_model_id: "random_forest", generation_failures: [],
    rows: [
      { rank: 1, model_id: "random_forest", display_name: "随机森林分类器", model_type: "ensemble", primary_metric: "macro_f1", primary_score: 0.8421, fit_time_sec: 2.31, model_size_kb: 384, fold_stability: { metric: "macro_f1", scores: [0.824, 0.851, 0.838, 0.856, 0.842], mean: 0.8422, std: 0.0112, minimum: 0.824, maximum: 0.856, fold_count: 5, status: "available", unavailable_reason: null }, status: "completed", is_best: true, detail_level: "full", warning_codes: [], error: null },
      { rank: 2, model_id: "gradient_boosting", display_name: "具有非常长名称用于验证布局的梯度提升分类器", model_type: "boosting", primary_metric: "macro_f1", primary_score: 0.8214, fit_time_sec: 2.76, model_size_kb: 216, fold_stability: { metric: "macro_f1", scores: [0.801, 0.829, 0.816, 0.834, 0.827], mean: 0.8214, std: 0.0116, minimum: 0.801, maximum: 0.834, fold_count: 5, status: "available", unavailable_reason: null }, status: "completed", is_best: false, detail_level: "light", warning_codes: [], error: null },
      { rank: 3, model_id: "logistic_regression", display_name: "逻辑回归分类器", model_type: "linear", primary_metric: "macro_f1", primary_score: 0.7862, fit_time_sec: 0.42, model_size_kb: 18, fold_stability: { metric: "macro_f1", scores: [0.774, 0.792, 0.781, 0.803, 0.781], mean: 0.7862, std: 0.0101, minimum: 0.774, maximum: 0.803, fold_count: 5, status: "available", unavailable_reason: null }, status: "completed", is_best: false, detail_level: "light", warning_codes: [], error: null },
      { rank: null, model_id: "svm", display_name: "支持向量机分类器", model_type: "kernel", primary_metric: "macro_f1", primary_score: null, fit_time_sec: null, model_size_kb: null, fold_stability: null, status: "failed", is_best: false, detail_level: "unavailable", warning_codes: [], error: "训练数据不满足模型约束" },
    ],
    limitations: ["模型大小为序列化部署 bundle 的大小，不代表目标设备 Flash 实测结果。", "Fold 稳定性和资源信息不参与最佳模型选择。"],
  },
};

export const reportFixture = {
  schema_version: "1.0",
  report_id: "report_1234567890abcdef1234567890abcdef",
  run_id: visualRunId,
  generated_at: "2026-08-23T10:30:00+08:00",
  generated_by: "rule",
  report_format: "html",
  content_sections: {
    basic: { run_id: visualRunId, experiment_name: experimentPlan.experiment_name, schema_version: "2.0" },
    experiment: { task_type: "classification", dataset: experimentPlan.filename, target: "target", metric: "macro_f1", validation: "stratified_k_fold" },
    leaderboard: {
      best_model: "random_forest",
      rows: [
        { rank: 1, model_id: "random_forest", model_name: "随机森林分类器", metric: "macro_f1", score: 0.8421, fit_time_sec: 1.25, is_best: true },
        { rank: 2, model_id: "logistic_regression", model_name: "逻辑回归分类器", metric: "macro_f1", score: 0.8042, fit_time_sec: 0.18, is_best: false },
        { rank: 3, model_id: "gradient_boosting", model_name: "具有较长名称的梯度提升分类器视觉回归模型", metric: "macro_f1", score: 0.7988, fit_time_sec: 2.42, is_best: false },
      ],
    },
    best_model_evaluation: { status: "recorded", model_id: "random_forest", model_name: "随机森林分类器", task_type: "binary_classification", primary_metric: "macro_f1", prediction_coverage: { original_count: 40, predicted_count: 40 }, warnings: [] },
    evidence_completeness: { overall_status: "complete", items: [{ label: "已确认方案", status: "recorded" }], limitations: [] },
    limitations: ["本报告不代表临床有效性。"],
  },
  limitations: ["本报告不代表临床有效性。", "本报告不代表监管合规。", "本报告不代表目标设备实测通过。"],
  checksum: "abc123",
  file_path: "[redacted]",
  file_size_bytes: 12345,
};

const historyNames = [
  experimentPlan.experiment_name,
  "uat_regression_20260818",
  "分类模型基线实验_带有较长名称用于测试换行",
  "部署约束分类实验",
  "回归稳定性验证",
  "分组验证实验",
];

export const historyFixture = {
  items: historyNames.map((name, index) => ({
    run_id: index === 0 ? visualRunId : `visual-run-${index}`,
    experiment_name: name,
    dataset_id: `dataset-${index}`,
    dataset_name: index % 2 ? "visual_regression_long_dataset_name_20260819.csv" : experimentPlan.filename,
    created_time: `2026-08-${String(19 - index).padStart(2, "0")}T${String(15 - index).padStart(2, "0")}:17:00+08:00`,
    status: "completed",
    task_type: index % 2 ? "regression" : "classification",
    best_model: index % 2 ? "ridge" : "random_forest",
    best_model_display_name: index % 2 ? "岭回归" : "随机森林分类器",
    best_score: index % 2 ? 0.2629 : 0.8421,
    metric: index % 2 ? "rmse" : "macro_f1",
    control_mode: "hybrid",
    plan_id: `plan-${index}`,
    plan_revision: 1,
    artifact_available: true,
    optimization_insight_count: 0,
  })),
  total: historyNames.length,
  page: 1,
  page_size: 20,
};

export const comparisonFixture = {
  experiment_a: historyFixture.items[0],
  experiment_b: historyFixture.items[1],
  design_comparison: [
    { field: "metric", label: "评价指标", experiment_a: "macro_f1", experiment_b: "rmse", changed: true, source: "Confirmed Plan" },
    { field: "validation", label: "验证策略", experiment_a: "stratified_k_fold", experiment_b: "k_fold", changed: true, source: "Confirmed Plan" },
    { field: "models", label: "模型范围", experiment_a: ["random_forest", "logistic_regression"], experiment_b: ["ridge", "random_forest_regressor"], changed: true, source: "Confirmed Plan" },
    { field: "control_mode", label: "实验控制模式", experiment_a: "hybrid", experiment_b: "hybrid", changed: false, source: "Run Record" },
  ],
  result_comparison: {
    best_model_a: "random_forest", best_model_b: "ridge", best_score_a: 0.8421, best_score_b: 0.2629,
    metric_a: "macro_f1", metric_b: "rmse", score_delta: null, directly_comparable: false,
    cv_std_a: 0.03, cv_std_b: 0.02, evaluation_metrics_a: {}, evaluation_metrics_b: {}, ranking_a: [], ranking_b: [], warning_codes_a: [], warning_codes_b: [],
  },
  insights: [
    { code: "DESIGN_CHANGED", message: "两个实验的评价指标、验证策略和模型范围不同。", source: "Experiment History" },
    { code: "METRIC_NOT_COMPARABLE", message: "两个实验的评价指标不同，最佳分数不适合直接比较。", source: "Experiment History" },
  ],
  comparability: {
    schema_version: "1.0", run_a: historyFixture.items[0].run_id, run_b: historyFixture.items[1].run_id,
    status: "not_comparable", checks: { task: false, dataset_hash: false, target: true, feature_schema: false, metric: false, metric_direction: false, validation: false, split: false, evaluation: true },
    reasons: ["任务类型不同或缺失", "数据内容指纹不同或缺失", "评价指标不同或缺失", "验证策略不同或缺失"],
  },
};

export const navigationFixture = { total: historyNames.length, running: 0, completed: historyNames.length, failed: 0, agent: 3, model_packages: 2, reproductions: 0, deployment_validations: 0 };

export const historyDetailFixture = {
  experiment: historyFixture.items[0],
  timeline: [
    { code: "plan_confirmed", label: "实验方案确认", status: "recorded", occurred_at: "2026-08-19T09:05:00+08:00", source: "Confirmed Plan" },
    { code: "run_completed", label: "实验运行完成", status: "recorded", occurred_at: "2026-08-19T09:17:00+08:00", source: "Run Service" },
  ],
};

export const designSnapshotFixture = {
  schema_version: "1.0",
  run_id: visualRunId,
  available: true,
  read_only: true,
  status: "completed",
  plan_id: confirmedPlan.plan_id,
  plan_revision: confirmedPlan.revision,
  execution_mode: "single_run",
  confirmed_plan: confirmedPlan,
  experiment_plan: experimentPlan,
  agent_session: null,
  agent_match: "none",
  limitations: [],
};

export const llmFixture = { provider_type: "deepseek_glm", base_url: "https://api.deepseek.com", model: "deepseek-v4-flash", api_key_configured: true, timeout_seconds: 30, enabled: true, privacy_mode: true, last_connection_status: "available", last_connection_error: null, updated_at: "2026-08-19T08:30:00+08:00", effective_mode: "llm", agent_optimization_mode: "llm_guided", agent_mode_effective: "llm_guided" };
export const workspaceFixture = { generated_at: "2026-08-19T09:10:00+08:00", total_file_count: 28, total_size_bytes: 5242880, categories: [{ category: "experiments", file_count: 12, size_bytes: 3145728 }, { category: "exports", file_count: 6, size_bytes: 1048576 }, { category: "temporary", file_count: 10, size_bytes: 1048576 }], retention_policy: "实验与交付记录长期保留，临时文件可按策略清理。" };
