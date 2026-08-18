import { AlertTriangle, CheckCircle2, Clock3, Lock, PencilLine, XCircle } from "lucide-react";

import type { AgentOptimizationDraft, CapabilityItem, ConfirmedSetupPlan, ExecutionMode, PlanPreviewV2 } from "../../types/setupV2";
import { describeTechnicalMessage } from "../presentation/userFacingError";
import { modelLabel } from "../presentation/displayLabels";
import { displayDecision, proposalRows, sourceClass, sourceLabel } from "./setupPresentation";

type Props = {
  preview: PlanPreviewV2;
  revision: number;
  confirmedPlan: ConfirmedSetupPlan | null;
  confirming: boolean;
  error: string | null;
  executionMode: ExecutionMode;
  agentDraft: AgentOptimizationDraft;
  onBack: () => void;
  onConfirm: () => void;
  readOnly?: boolean;
};

export function PlanProposalPanel({ preview, revision, confirmedPlan, confirming, error, executionMode, agentDraft, onBack, onConfirm, readOnly = false }: Props) {
  const capability = preview.capability_check;
  const canConfirm = preview.constraint_valid && Boolean(capability?.can_confirm);
  return (
    <div className="setup-v2-stack">
      <section className="studio-panel proposal-hero">
        <div><span className="studio-kicker">实验方案确认 · 第 {revision} 版</span><h2>{confirmedPlan ? `第 ${revision} 版实验方案报告` : canConfirm ? "方案已完成确认前检查" : "方案需要调整"}</h2><p>该方案由规则引擎根据数据分析结果、用户确认和实验控制方式生成。确认后将形成不可变的方案快照。</p></div>
        <span className={`proposal-status ${canConfirm ? "success" : "danger"}`}>{canConfirm ? <CheckCircle2 size={16} /> : <AlertTriangle size={16} />}{confirmedPlan ? "已确认" : canConfirm ? "可以确认" : "不可确认"}</span>
      </section>

      <section className="studio-panel plan-report-section plan-summary-panel"><div className="studio-section-heading"><div><span className="studio-kicker">实验方案摘要</span><h2>最终执行内容</h2></div><span className={`capability-summary ${canConfirm ? "supported" : "unsupported"}`}>{canConfirm ? "可执行" : "暂不可执行"}</span></div><dl className="plan-summary-list"><div><dt>实验名称</dt><dd>{preview.plan.experiment_name}</dd></div><div><dt>目标变量</dt><dd>{preview.plan.target_column}</dd></div><div><dt>分组字段</dt><dd>{preview.plan.group_column || "未设置"}</dd></div><div><dt>主指标</dt><dd>{preview.plan.metric.primary}</dd></div><div><dt>验证方式</dt><dd>{preview.plan.validation.strategy}</dd></div><div><dt>模型范围</dt><dd>{preview.plan.models.included.map((model) => model.display_name).join("、") || "无可执行模型"}</dd></div><div><dt>数据集</dt><dd>{preview.plan.filename} · {preview.plan.rows} 行</dd></div><div><dt>任务类型</dt><dd>{displayDecision(preview.task_type)}</dd></div><div><dt>特征</dt><dd>{preview.plan.feature_columns.length} 个</dd></div><div><dt>预算摘要</dt><dd>{executionMode === "single_run" ? "单次验证" : `最多 ${agentDraft.maxRounds} 轮 / ${agentDraft.maxTotalTrials} Trial / ${agentDraft.maxRuntimeMinutes} 分钟`}</dd></div><div><dt>Flash 上限</dt><dd>{preview.plan.resource_constraints?.flash_limit_enabled ? `${preview.plan.resource_constraints.flash_limit_kb} KB` : "未限制"}</dd></div><div><dt>RAM 上限</dt><dd>{preview.plan.resource_constraints?.ram_limit_enabled ? `${preview.plan.resource_constraints.ram_limit_kb} KB` : "当前版本暂不支持准确评估"}</dd></div></dl></section>

      <details className="studio-panel plan-report-section plan-evidence-disclosure"><summary><span><small>辅助证据</small><strong>方案字段、决定方与锁定理由</strong></span><span>展开查看</span></summary><div className="plan-basis-table"><div className="plan-basis-head"><span>配置项</span><span>最终值</span><span>决定方</span><span>设计依据</span></div><PlanBasisRow label="任务类型" decision={preview.task_type}/>{proposalRows(preview).map(({ field, label, decision }) => <PlanBasisRow key={field} label={label} decision={decision}/>)}</div></details>

      <CapabilityPanel preview={preview} />

      {preview.issues.length ? <section className="studio-panel"><div className="studio-section-heading"><div><span className="studio-kicker">方案问题</span><h2>需要处理的配置问题</h2></div></div><ul className="proposal-issue-list">{preview.issues.map((issue) => <li key={`${issue.field}-${issue.code}`}><AlertTriangle size={16}/><span><strong>{issue.field}</strong>{issue.message}</span></li>)}</ul></section> : null}
      {error ? <div className="studio-alert danger" role="alert">{error}</div> : null}
      {!confirmedPlan && !readOnly ? <div className="studio-actions split plan-confirmation-actions"><button className="secondary-button" type="button" onClick={onBack}><PencilLine size={15}/>返回修改设置</button><p className="confirmation-inline-note">点击确认后，将生成不可变方案快照；本阶段不会启动训练。若返回修改目标字段、评价指标、验证方式、模型范围或资源约束，需要重新生成并确认新方案。</p><button className="primary-button large" type="button" disabled={!canConfirm || confirming} onClick={onConfirm}>{confirming ? "正在确认..." : "确认实验方案"}</button></div> : null}
    </div>
  );
}

function PlanBasisRow({ label, decision }: { label: string; decision: PlanPreviewV2["task_type"] }) {
  return <div className="plan-basis-row"><strong>{label}</strong><span>{displayDecision(decision)}</span><SourceBadge source={decision.source} locked={decision.locked}/><p>{decision.reason}</p></div>;
}

function CapabilityPanel({ preview }: { preview: PlanPreviewV2 }) {
  const capability = preview.capability_check;
  if (!capability) return <section className="studio-panel"><div className="studio-alert danger">执行能力检查结果缺失，暂时不能确认方案。</div></section>;
  const title = capability.overall_status === "supported" ? "当前方案可以执行" : capability.overall_status === "adjusted" ? "部分配置将在执行时调整" : "当前方案无法执行";
  const adjusted = capability.items.filter((item) => item.status === "adjusted").length;
  const unsupported = capability.items.filter((item) => item.status === "unsupported").length;
  return <details className="studio-panel capability-panel capability-disclosure" open={unsupported > 0}><summary><span><small>执行前检查</small><strong>{title}</strong></span><span className={`capability-summary ${capability.overall_status}`}>{statusLabel(capability.overall_status)}</span></summary><div className="studio-metric-strip"><div className="studio-metric"><span>检查项目</span><strong>{capability.items.length}</strong></div><div className="studio-metric"><span>执行时调整</span><strong>{adjusted}</strong></div><div className="studio-metric"><span>阻塞问题</span><strong>{unsupported}</strong></div></div><p className="studio-note">下方展示方案设计值与真实执行能力之间的差异；确认方案不会立即启动训练。</p><div className="capability-list">{capability.items.map((item) => <CapabilityRow key={`${item.field}-${item.label}`} item={item} preview={preview}/>)}</div></details>;
}

function CapabilityRow({ item, preview }: { item: CapabilityItem; preview: PlanPreviewV2 }) {
  const Icon = item.status === "supported" ? CheckCircle2 : item.status === "adjusted" ? Clock3 : XCircle;
  const explanation = describeTechnicalMessage(item.message, item.message);
  const names = Object.fromEntries(preview.plan.models.included.map((model) => [model.id, model.display_name]));
  const details = adjustmentDetails(item.message);
  return <div className={`capability-row ${item.status}`}><Icon size={19}/><div><strong>{item.label}</strong>{item.status === "adjusted" ? <div className="execution-difference"><span><b>方案值</b>{formatValue(item.requested_value, item.field, names)}</span><span><b>实际执行值</b>{formatValue(item.effective_value, item.field, names)}</span><span><b>调整原因</b>{details.reason}</span><span><b>影响</b>{details.impact}</span><span><b>建议操作</b>{details.advice}</span></div> : <p>{explanation.message}</p>}{explanation.nextStep && item.status !== "adjusted" ? <small className="capability-next-step">下一步：{explanation.nextStep}</small> : null}</div><span>{statusLabel(item.status)}</span></div>;
}

function statusLabel(status: CapabilityItem["status"]) {
  return status === "supported" ? "可以执行" : status === "adjusted" ? "会自动调整" : "无法执行";
}

function formatValue(value: unknown, field = "", names: Record<string, string> = {}) {
  if (Array.isArray(value)) return value.map((item) => field === "models" ? modelLabel(String(item), names) : String(item)).join("、");
  if (value === null || value === undefined || value === "") return "无";
  return String(value);
}

function adjustmentDetails(message: string) {
  const reason = message.match(/原因：([^；]+)/)?.[1] || message;
  const impact = message.match(/影响：([^；]+)/)?.[1] || "实际执行内容与方案设计存在差异。";
  const advice = message.match(/建议：(.+)$/)?.[1] || "确认差异可以接受；如影响实验目的，请返回实验设计调整配置。";
  return { reason, impact, advice };
}

function SourceBadge({ source, locked }: { source: "user" | "planner" | "default"; locked: boolean }) {
  return <div className="proposal-meta"><span className={`decision-source ${sourceClass(source)}`}>{sourceLabel(source)}</span>{locked ? <span className="locked-badge"><Lock size={12}/>已锁定</span> : null}</div>;
}
