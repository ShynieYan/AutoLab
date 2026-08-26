import type { DatasetSummary, ExperimentPlan } from "./p0";

export type DecisionSource = "user" | "planner" | "default";
export type DecisionField =
  | "target"
  | "task_type"
  | "group"
  | "positive_class"
  | "features"
  | "metric"
  | "validation"
  | "models"
  | "search_budget"
  | "resource_constraints";
export type ControlMode = "ai_auto" | "hybrid" | "expert";

export type TargetDistributionItem = {
  label: string;
  count: number;
  ratio: number;
};

export type DatasetFacts = {
  task_type:
    | "binary_classification"
    | "multiclass_classification"
    | "regression"
    | "unknown";
  task_type_label: string;
  target_column: string | null;
  sample_count: number;
  feature_count: number;
  missing_rate: number;
  target_distribution: TargetDistributionItem[];
};

export type ReviewRisk = {
  risk_code: string;
  level: "提示" | "警告" | "严重";
  title: string;
  description: string;
  impact: string;
  suggestion: string;
};

export type ReviewQuestion = {
  question_code: string;
  question: string;
  options: Array<{ value: unknown; label: string }>;
};

export type ExperimentOption = {
  value: string;
  label: string;
  description: string;
  available?: boolean;
  unavailable_reason?: string | null;
};

export type ModelCapability = {
  model_id: string;
  display_name_cn: string;
  task_type: "classification" | "regression";
  available: boolean;
  dependency_status: string;
  supports_probability: boolean;
  supports_feature_importance: boolean;
  memory_level: string;
  training_cost_level: string;
  deployment_size_estimate: string;
  excluded_reason?: string | null;
};

export type AIReview = {
  schema_version: "2.0";
  dataset_id: string;
  dataset_facts: DatasetFacts;
  risks: ReviewRisk[];
  questions: ReviewQuestion[];
  configuration_options: {
    metrics: ExperimentOption[];
    validations: ExperimentOption[];
    models: ExperimentOption[];
    search_budgets: ExperimentOption[];
  };
  source: "rule_based";
  reviewed_at?: string;
};

export type FieldDecision = {
  value: unknown;
  source: DecisionSource;
  locked: boolean;
  reason: string;
  display_value?: string | null;
};

export type ExperimentControl = {
  mode: ControlMode;
  optimization_enabled: false;
  metric_constraint: FieldConstraint;
  validation_constraint: FieldConstraint;
  model_constraint: FieldConstraint;
  search_constraint: FieldConstraint;
};

export type FieldConstraint = {
  source: DecisionSource;
  locked: boolean;
};

export type PlanPreviewIssue = {
  code: string;
  field: string;
  level: "警告" | "错误";
  message: string;
};

export type PlanPreviewV2Request = {
  dataset_id: string;
  review: AIReview;
  control: ExperimentControl;
  field_decisions: Partial<Record<DecisionField, FieldDecision>>;
  experiment_name?: string | null;
  plan_id?: string | null;
  previous_revision?: number | null;
};

export type PlanStatus =
  | "draft"
  | "confirmed"
  | "running"
  | "completed"
  | "failed"
  | "stale"
  | "expired";
export type SetupExecutionStatus =
  "idle" | "starting" | "running" | "completed" | "failed";
export type CapabilityStatus = "supported" | "adjusted" | "unsupported";

export type CapabilityItem = {
  field: string;
  label: string;
  status: CapabilityStatus;
  requested_value: unknown;
  effective_value: unknown;
  message: string;
};

export type CapabilityCheck = {
  overall_status: CapabilityStatus;
  can_confirm: boolean;
  checked_at: string;
  items: CapabilityItem[];
};

export type PlanPreviewV2 = {
  schema_version: "2.0";
  dataset_id: string;
  source: "rule_based";
  control_mode: ControlMode;
  task_type: FieldDecision;
  decisions: Record<DecisionField, FieldDecision>;
  plan: ExperimentPlan;
  constraint_valid: boolean;
  issues: PlanPreviewIssue[];
  risks: ReviewRisk[];
  plan_id: string | null;
  revision: number;
  status: PlanStatus;
  capability_check: CapabilityCheck | null;
};

export type ConfirmedSetupPlan = {
  plan_id: string;
  revision: number;
  dataset_id: string;
  experiment_control: ExperimentControl;
  field_decisions: Record<DecisionField, FieldDecision>;
  experiment_plan: ExperimentPlan;
  confirmed_at: string;
  review_completed_at?: string | null;
  plan_generated_at?: string | null;
  confirmed_by: string;
  status: PlanStatus;
  capability_check: CapabilityCheck;
};

export type PlanStateResponse = {
  plan_id: string;
  revision: number;
  status: PlanStatus;
  preview: PlanPreviewV2;
  confirmed_plan: ConfirmedSetupPlan | null;
};

export type SetupStage = "analysis" | "settings" | "confirmation";
export type ConfirmationStatus = "draft" | "ready" | "confirmed";
export type ExecutionMode = "single_run" | "agent_optimization";

export type OptimizationTemplate =
  "performance" | "stability" | "minority" | "deployment" | "custom";
export type OptimizationStrength = "quick" | "standard" | "advanced";

export type AgentOptimizationDraft = {
  template: OptimizationTemplate;
  strength: OptimizationStrength;
  targetValue: number | null;
  maxRounds: number;
  maxTotalTrials: number;
  maxRuntimeMinutes: number;
  considerModelSize: boolean;
  considerStability: boolean;
  mutableFields: string[];
  authorizationConfirmed: boolean;
};

export type SemanticConfirmation = {
  target: FieldDecision | null;
  group: FieldDecision | null;
};

export type SetupSession = {
  dataset: DatasetSummary;
  aiReview: AIReview | null;
  semanticConfirmation: SemanticConfirmation;
  controlMode: ControlMode;
  fieldDecisions: Partial<Record<DecisionField, FieldDecision>>;
  planPreview: PlanPreviewV2 | null;
  planId: string | null;
  planRevision: number;
  planStatus: PlanStatus | null;
  capabilityCheck: CapabilityCheck | null;
  confirmedPlan: ConfirmedSetupPlan | null;
  confirmedPlanId: string | null;
  runId: string | null;
  executionStatus: SetupExecutionStatus;
  confirmationStatus: ConfirmationStatus;
  currentStage: SetupStage;
  executionMode: ExecutionMode;
  agentOptimizationDraft: AgentOptimizationDraft;
};
