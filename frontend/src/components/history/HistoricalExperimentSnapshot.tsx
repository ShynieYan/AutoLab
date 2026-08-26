import { LockKeyhole, ShieldCheck } from "lucide-react";

import type { ExperimentDesignSnapshot, ExperimentPlan } from "../../types/p0";
import type { AgentOptimizationDraft, ConfirmedSetupPlan, FieldDecision, PlanPreviewV2 } from "../../types/setupV2";
import { metricLabel, modelLabel, searchBudgetLabel, taskTypeLabel, validationLabel } from "../presentation/displayLabels";
import { PlanProposalPanel } from "../setup/PlanProposalPanel";

type Props = {
  snapshot: ExperimentDesignSnapshot;
  mode: "design" | "plan";
};

export function HistoricalExperimentSnapshot({ snapshot, mode }: Props) {
  const plan = snapshot.experiment_plan;
  if (!plan) return <MissingSnapshot snapshot={snapshot} />;
  if (mode === "plan") return <HistoricalPlan snapshot={snapshot} plan={plan} />;
  return <HistoricalDesign snapshot={snapshot} plan={plan} />;
}

function HistoricalDesign({ snapshot, plan }: { snapshot: ExperimentDesignSnapshot; plan: ExperimentPlan }) {
  const confirmed = snapshot.confirmed_plan;
  const decisions = confirmed?.field_decisions;
  const session = snapshot.agent_session;
  const primary = session?.goal.objectives.find((item) => item.priority === "primary") ?? null;
  const budget = session?.authorization.budget_grant;
  const template = session?.goal.optimization_template;
  const mutable = session?.authorization.permission_envelope.mutable_fields ?? [];
  const flash = plan.resource_constraints;
  return <div className="historical-snapshot-stack">
    <SnapshotNotice snapshot={snapshot} />
    <section className="studio-panel historical-design-section">
      <SectionHeading index="1" title="数据定义" description="以下内容来自该 Run 启动时保存的不可变方案快照。" />
      <dl className="historical-fact-grid">
        <Fact label="数据集" value={`${plan.filename} · ${plan.rows} 行 / ${plan.columns} 列`} decision={null}/>
        <Fact label="目标变量" value={plan.target_column} decision={decisions?.target}/>
        <Fact label="分组字段" value={plan.group_column || "不使用分组字段"} decision={decisions?.group}/>
        <Fact label="特征范围" value={`${plan.feature_columns.length} 个特征`} decision={decisions?.features}/>
      </dl>
      <details className="historical-value-disclosure"><summary>查看已确认特征</summary><div className="historical-chip-list">{plan.feature_columns.map((item) => <span key={item}>{item}</span>)}</div></details>
    </section>
    <section className="studio-panel historical-design-section">
      <SectionHeading index="2" title="模型与验证" description="评价指标和验证策略在本次 Session 内保持锁定。" />
      <dl className="historical-fact-grid">
        <Fact label="实验名称" value={plan.experiment_name} decision={null}/>
        <Fact label="任务类型" value={taskTypeLabel(plan.task.task_type)} decision={null}/>
        <Fact label="评价指标" value={metricLabel(plan.metric.primary)} decision={decisions?.metric}/>
        <Fact label="验证策略" value={validationLabel(plan.validation.strategy)} decision={decisions?.validation}/>
        <Fact label="单轮搜索深度" value={searchBudgetLabel(plan.trial_budget)} decision={decisions?.search_budget}/>
        <Fact label="候选模型" value={`${plan.models.included.length} 个`} decision={decisions?.models}/>
      </dl>
      <div className="historical-chip-list">{plan.models.included.map((item) => <span key={item.id}>{item.display_name || modelLabel(item.id)}</span>)}</div>
    </section>
    <section className="studio-panel historical-design-section">
      <SectionHeading index="3" title="Agent 目标与预算" description={snapshot.execution_mode === "single_run" ? "该实验采用单次运行，没有 Agent 自动优化授权。" : "确认授权只限定 Agent 的可操作边界，不代表可以重复启动。"} />
      {session ? <>
        <dl className="historical-fact-grid">
          <Fact label="优化目标" value={templateLabel(template)} decision={null}/>
          <Fact label="锁定评价指标" value={metricLabel(primary?.metric ?? plan.metric.primary)} decision={null}/>
          <Fact label="停止目标值" value={primary?.target_value == null ? "未设置，按收敛或预算停止" : `${primary.operator} ${primary.target_value}`} decision={null}/>
          <Fact label="优化强度" value={strengthLabel(budget?.max_rounds, budget?.max_total_trials)} decision={null}/>
          <Fact label="总预算" value={`${budget?.max_rounds ?? "-"} Round / ${budget?.max_total_trials ?? "-"} Trial`} decision={null}/>
          <Fact label="最长运行时间" value={`${budget?.max_runtime_minutes ?? "-"} 分钟`} decision={null}/>
        </dl>
        <div className="historical-permission-summary"><ShieldCheck size={18}/><div><strong>已确认的 Agent 授权范围</strong><p>{mutable.map(mutableFieldLabel).join("、") || "未授权可调整字段"}</p></div></div>
      </> : <p className="studio-note">{snapshot.execution_mode === "agent_optimization" ? "未保存可关联的 Agent 会话，优化目标与预算证据不完整。" : "仅执行已确认方案一次。"}</p>}
    </section>
    <section className="studio-panel historical-design-section">
      <SectionHeading index="3.3" title="部署资源约束" description="Flash 限制是硬约束；部署优先只影响满足硬约束后的候选排序。" />
      <dl className="historical-fact-grid">
        <Fact label="Flash 模型大小上限" value={flash?.flash_limit_enabled ? `${flash.flash_limit_kb} KB（硬约束）` : "未设置"} decision={decisions?.resource_constraints}/>
        <Fact label="RAM 上限" value="当前版本不作为已实现硬约束" decision={null}/>
      </dl>
    </section>
  </div>;
}

function HistoricalPlan({ snapshot, plan }: { snapshot: ExperimentDesignSnapshot; plan: ExperimentPlan }) {
  const confirmed = snapshot.confirmed_plan;
  const agentDraft = agentDraftFromSnapshot(snapshot, plan);
  const decisions = confirmed?.field_decisions ?? decisionsFromPlan(plan);
  const capability = confirmed?.capability_check ?? {
    overall_status: "supported" as const,
    can_confirm: true,
    checked_at: snapshot.agent_session?.created_at ?? new Date(0).toISOString(),
    items: [],
  };
  const historicalConfirmed: ConfirmedSetupPlan = confirmed ?? {
    plan_id: snapshot.plan_id ?? `historical-${snapshot.run_id}`,
    revision: snapshot.plan_revision ?? 1,
    dataset_id: plan.dataset_id,
    experiment_control: {
      mode: "hybrid",
      optimization_enabled: false,
      metric_constraint: { source: "planner", locked: true },
      validation_constraint: { source: "planner", locked: true },
      model_constraint: { source: "planner", locked: true },
      search_constraint: { source: "planner", locked: true },
    },
    field_decisions: decisions,
    experiment_plan: plan,
    confirmed_at: snapshot.agent_session?.created_at ?? new Date(0).toISOString(),
    confirmed_by: "historical_snapshot",
    status: "confirmed",
    capability_check: capability,
  };
  const preview: PlanPreviewV2 = {
    schema_version: "2.0",
    dataset_id: historicalConfirmed.dataset_id,
    source: "rule_based",
    control_mode: historicalConfirmed.experiment_control.mode,
    task_type: {
      value: plan.task.task_type,
      display_value: taskTypeLabel(plan.task.task_type),
      source: "planner",
      locked: true,
      reason: "任务类型来自该历史实验保存的已确认方案。",
    },
    decisions,
    plan,
    constraint_valid: capability.can_confirm,
    issues: [],
    risks: [],
    plan_id: historicalConfirmed.plan_id,
    revision: historicalConfirmed.revision,
    status: historicalConfirmed.status,
    capability_check: capability,
  };
  return <div className="historical-plan-view">
    {snapshot.limitations.length ? <div className="studio-alert warning historical-plan-note" role="status">部分历史字段来源未保存，页面已按本次 Run 的实际实验计划恢复为只读方案。</div> : null}
    <PlanProposalPanel preview={preview} revision={historicalConfirmed.revision} confirmedPlan={historicalConfirmed} confirming={false} error={null} executionMode={snapshot.execution_mode ?? "single_run"} agentDraft={agentDraft} onBack={() => undefined} onConfirm={() => undefined} readOnly />
  </div>;
}

function decisionsFromPlan(plan: ExperimentPlan): PlanPreviewV2["decisions"] {
  const decision = (value: unknown, reason: string): FieldDecision => ({ value, source: "planner", locked: true, reason });
  return {
    target: decision(plan.target_column, "来自该 Run 保存的实验计划。"),
    task_type: decision(
      plan.task.task_type === "regression"
        ? "regression"
        : plan.task.subtype === "binary"
          ? "binary_classification"
          : "multiclass_classification",
      "来自该 Run 保存的实验计划。",
    ),
    group: decision(plan.group_column, "来自该 Run 保存的实验计划。"),
    positive_class: decision(plan.task.positive_label ?? null, "来自该 Run 保存的实验计划。"),
    features: decision(plan.feature_columns, "来自该 Run 保存的实验计划。"),
    metric: decision(plan.metric.primary, "来自该 Run 保存的实验计划。"),
    validation: decision(plan.validation.strategy, "来自该 Run 保存的实验计划。"),
    models: decision(plan.models.included.map((item) => item.id), "来自该 Run 保存的实验计划。"),
    search_budget: decision(plan.trial_budget, "来自该 Run 保存的实验计划。"),
    resource_constraints: decision(plan.resource_constraints ?? {}, "来自该 Run 保存的实验计划。"),
  };
}

function SnapshotNotice({ snapshot }: { snapshot: ExperimentDesignSnapshot }) {
  return <section className="studio-alert warning historical-readonly-notice" role="status"><LockKeyhole size={19}/><div><strong>历史快照 · 仅供查看</strong><p>展示的是 Run {snapshot.run_id} 启动时保存的设置；不能修改、重新确认或重复启动。</p>{snapshot.limitations.map((item) => <small key={item}>{limitationLabel(item)}</small>)}</div></section>;
}

function MissingSnapshot({ snapshot, plan }: { snapshot: ExperimentDesignSnapshot; plan?: ExperimentPlan }) {
  return <div className="historical-snapshot-stack"><SnapshotNotice snapshot={snapshot}/><section className="studio-panel empty-state"><LockKeyhole size={28}/><h2>{plan ? "已恢复部分实验设计" : "无法恢复实验设计"}</h2><p>{snapshot.limitations.join(" ") || "该历史实验没有保存可用的设计证据。"}</p>{plan ? <dl className="historical-fact-grid"><Fact label="实验名称" value={plan.experiment_name} decision={null}/><Fact label="目标变量" value={plan.target_column} decision={null}/><Fact label="评价指标" value={metricLabel(plan.metric.primary)} decision={null}/><Fact label="验证策略" value={validationLabel(plan.validation.strategy)} decision={null}/></dl> : null}</section></div>;
}

function SectionHeading({ index, title, description }: { index: string; title: string; description: string }) {
  return <div className="studio-section-heading"><div><span className="studio-kicker">{index}</span><h2>{title}</h2><p>{description}</p></div></div>;
}

function Fact({ label, value, decision }: { label: string; value: string; decision?: FieldDecision | null }) {
  return <div><dt>{label}</dt><dd>{value}</dd>{decision ? <small>{sourceLabel(decision.source)} · {decision.locked ? "已锁定" : "未锁定"}</small> : null}</div>;
}

function sourceLabel(value: string) { return value === "user" ? "用户设置" : value === "planner" ? "系统推荐" : "系统默认"; }
function limitationLabel(value: string) {
  if (value.includes("未保存已确认方案")) return "当前 Run 记录未包含已确认方案；这通常表示实验创建于快照能力启用之前，现有实验计划仍会按记录只读展示。";
  if (value.includes("未保存实验计划")) return "当前 Run 记录未包含可恢复的实验计划，因此无法展示完整设计；这不代表本次页面加载或保存操作失败。";
  return value;
}
function templateLabel(value?: string) { return ({ performance: "性能优先", stability: "稳定性优先", minority: "少数类优先", deployment: "部署优先", custom: "自定义" } as Record<string, string>)[value ?? ""] ?? "未记录"; }
function strengthLabel(rounds?: number, trials?: number) { return rounds === 2 && trials === 30 ? "快速" : rounds === 3 && trials === 100 ? "标准" : "自定义"; }
function mutableFieldLabel(value: string) { return ({ class_imbalance: "类别不平衡策略", models: "候选模型", search_space: "搜索空间", trial_allocation: "Trial 分配", model_complexity: "模型复杂度" } as Record<string, string>)[value] ?? value; }

function agentDraftFromSnapshot(snapshot: ExperimentDesignSnapshot, plan: ExperimentPlan): AgentOptimizationDraft {
  const session = snapshot.agent_session;
  const budget = session?.authorization.budget_grant;
  const primary = session?.goal.objectives.find((item) => item.priority === "primary");
  const hasStability = session?.goal.constraints?.some((item) => item.field === "cv_std_worsening") ?? false;
  return {
    template: session?.goal.optimization_template ?? "performance",
    strength: budget?.max_rounds === 2 && budget.max_total_trials === 30 ? "quick" : budget?.max_rounds === 3 && budget.max_total_trials === 100 ? "standard" : "advanced",
    targetValue: primary?.target_value ?? null,
    maxRounds: budget?.max_rounds ?? 1,
    maxTotalTrials: budget?.max_total_trials ?? 1,
    maxRuntimeMinutes: budget?.max_runtime_minutes ?? 1,
    considerModelSize: Boolean(plan.resource_constraints?.flash_limit_enabled),
    considerStability: hasStability,
    mutableFields: session?.authorization.permission_envelope.mutable_fields ?? [],
    authorizationConfirmed: Boolean(session),
  };
}
