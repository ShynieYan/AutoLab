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

export const resultFixture = {
  status: "completed",
  experiment_id: experimentPlan.experiment_name,
  best_model: "random_forest",
  ranking: [
    { rank: 1, model_id: "random_forest", score: 0.8421, metric: "macro_f1", best_params: { n_estimators: 160, max_depth: 8 }, fit_time_sec: 2.31 },
    { rank: 2, model_id: "gradient_boosting", score: 0.8214, metric: "macro_f1", best_params: { n_estimators: 120 }, fit_time_sec: 2.76 },
    { rank: 3, model_id: "logistic_regression", score: 0.7862, metric: "macro_f1", best_params: { C: 1 }, fit_time_sec: 0.42 },
  ],
  metrics: { _validation: { strategy: "stratified_k_fold", fold_count: 5, warnings: [] } },
  failed_models: [],
  logs: runStatusFixture.log_lines,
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
  evaluation_summary: { available: false, best_model_id: "random_forest", models: [], generation_failure_count: 0, store_failure_count: 0, unavailable_reason: "视觉回归固定数据不加载评估 Artifact。" },
  experiment_source: null,
  model_display_names: { logistic_regression: "逻辑回归分类器", random_forest: "随机森林分类器", gradient_boosting: "梯度提升分类器" },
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
