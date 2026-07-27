import { useEffect, useMemo, useState } from "react";
import { Download, FlaskConical, ShieldCheck, TriangleAlert } from "lucide-react";

import {
  abandonExperimentSuggestion,
  createAdvisorCandidateDraft,
  generateExperimentSuggestion,
  getExperimentSuggestions
} from "../../api/client";
import type { ExperimentSuggestion } from "../../types/p0";

type Props = {
  runId: string;
  onCandidateCreated?: (planId: string) => void;
};

export function LLMOptimizationProposalCard({ runId, onCandidateCreated }: Props) {
  const [proposal, setProposal] = useState<ExperimentSuggestion | null>(null);
  const [selected, setSelected] = useState<string[]>([]);
  const [busy, setBusy] = useState<"load" | "generate" | "candidate" | "abandon" | null>("load");
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    setBusy("load");
    void getExperimentSuggestions(runId)
      .then((values) => { if (active) setProposal(values[0] ?? null); })
      .catch((reason) => { if (active) setError(messageOf(reason, "Proposal 加载失败")); })
      .finally(() => { if (active) setBusy(null); });
    return () => { active = false; };
  }, [runId]);

  const deltas = proposal?.proposed_deltas ?? proposal?.proposed_changes ?? [];
  const canCreate = Boolean(proposal?.can_create_draft && proposal.policy_gate_result.passed && selected.length);
  const llmState = useMemo(() => {
    if (!proposal) return "尚未生成";
    if (proposal.fallback_reason) return "规则回退";
    if (proposal.status === "rejected") return "已拒绝";
    if (proposal.status === "converted") return "已创建候选草案";
    if (proposal.status === "auto_adopted" || proposal.adopted_by_agent) return "已被 Agent 自动采纳";
    if (proposal.status === "abandoned") return "已放弃";
    return "待用户确认";
  }, [proposal]);

  async function generate() {
    setBusy("generate"); setError(null);
    try {
      const value = await generateExperimentSuggestion(runId, "llm", "");
      setProposal(value);
      setSelected(value.proposed_deltas.map((item) => item.change_id));
    } catch (reason) {
      setError(messageOf(reason, "LLM 优化建议生成失败"));
    } finally {
      setBusy(null);
    }
  }

  async function createCandidate() {
    if (!proposal) return;
    setBusy("candidate"); setError(null);
    try {
      const value = await createAdvisorCandidateDraft(proposal.proposal_id, selected);
      setProposal({ ...proposal, status: "converted", can_create_draft: false, validation_status: "candidate_validated" });
      if (value.preview.plan_id) onCandidateCreated?.(value.preview.plan_id);
    } catch (reason) {
      setError(messageOf(reason, "候选草案未通过 Validator / Compiler"));
    } finally {
      setBusy(null);
    }
  }

  async function abandon() {
    if (!proposal) return;
    setBusy("abandon"); setError(null);
    try { setProposal(await abandonExperimentSuggestion(proposal.proposal_id)); }
    catch (reason) { setError(messageOf(reason, "放弃 Proposal 失败")); }
    finally { setBusy(null); }
  }

  function download() {
    if (!proposal) return;
    const url = URL.createObjectURL(new Blob([JSON.stringify(proposal, null, 2)], { type: "application/json" }));
    const anchor = document.createElement("a");
    anchor.href = url; anchor.download = `${proposal.proposal_id}.json`;
    document.body.appendChild(anchor); anchor.click(); anchor.remove(); URL.revokeObjectURL(url);
  }

  return <section className="studio-panel llm-proposal-card" aria-labelledby="llm-proposal-title">
    <div className="studio-section-heading">
      <div><span className="studio-kicker">OptimizationProposal V1</span><h2 id="llm-proposal-title">LLM 优化建议 · 实验性</h2></div>
      <span className={`studio-status-pill ${proposal?.policy_gate_result.passed ? "" : "warning"}`}>{llmState}</span>
    </div>
    <div className="studio-alert warning">LLM 生成的是建议草案，未经系统校验和用户确认，不代表已执行。</div>
    <p className="studio-note">仅向 LLM 发送后端生成的安全摘要；不会发送原始数据、绝对路径、密钥、模型文件或完整日志。</p>
    <div className="studio-actions">
      <button className="primary-button" type="button" disabled={busy !== null} onClick={() => void generate()}>
        <FlaskConical size={16}/>{busy === "generate" ? "正在生成…" : "生成 LLM 优化建议"}
      </button>
    </div>
    {error ? <div className="studio-alert danger" role="alert">{error}</div> : null}
    {proposal ? <>
      <div className="studio-metric-strip">
        <Info label="LLM 状态" value={llmState}/>
        <Info label="Provider / Model" value={`${proposal.provider || "未配置"} / ${proposal.model || "未配置"}`}/>
        <Info label="生成时间" value={new Date(proposal.created_at).toLocaleString()}/>
        <Info label="Validation" value={proposal.validation_status}/>
      </div>
      {proposal.fallback_reason ? <div className="studio-alert warning">{proposal.fallback_reason}</div> : null}
      <ProposalList title="观察结论" values={proposal.observations.map((item) => item.message)}/>
      <h3>建议动作</h3>
      <div className="advisor-list">{deltas.map((item) => <label className="advisor-change" key={item.change_id}>
        <input type="checkbox" disabled={!proposal.can_create_draft} checked={selected.includes(item.change_id)}
          onChange={() => setSelected((current) => current.includes(item.change_id) ? current.filter((id) => id !== item.change_id) : [...current, item.change_id])}/>
        <span><strong>{item.delta_type} · {item.operation}</strong><small>{item.reason}</small></span>
      </label>)}</div>
      <ProposalList title="预计收益" values={proposal.expected_benefits}/>
      <ProposalList title="预计成本与风险" values={[...proposal.expected_costs, ...proposal.risks]}/>
      <h3>证据引用</h3>
      <div className="evidence-list">{proposal.evidence_refs.map((item) => <article key={item.source}><strong>{item.source}</strong><p>{item.summary}</p></article>)}</div>
      <h3>Policy Gate 结果</h3>
      <div className={`studio-alert ${proposal.policy_gate_result.passed ? "success" : "danger"}`}>
        {proposal.policy_gate_result.passed ? <><ShieldCheck size={16}/> 已通过 Proposal Policy Gate；仍不可执行。</> :
          <><TriangleAlert size={16}/> 已拒绝：{proposal.policy_gate_result.rejection_reasons.join("；")}</>}
      </div>
      {proposal.forbidden_changes_detected.length ? <p className="studio-note">拒绝项：{proposal.forbidden_changes_detected.join("、")}</p> : null}
      <div className="studio-actions">
        <button className="primary-button" type="button" disabled={!canCreate || busy !== null} onClick={() => void createCandidate()}>
          {busy === "candidate" ? "Validator / Compiler 校验中…" : "确认并创建候选草案"}
        </button>
        <button className="secondary-button" type="button" disabled={busy !== null || proposal.status !== "draft"} onClick={() => void abandon()}>放弃建议</button>
        <button className="secondary-button" type="button" onClick={download}><Download size={16}/>下载 Proposal JSON</button>
      </div>
      <p className="studio-note">确认后只生成候选 Plan Preview；候选草案仍需 Validator / Compiler 和后续用户确认，通过前不能启动 Run。</p>
    </> : busy !== "load" ? <p className="insight-empty">尚未生成 LLM Optimization Proposal。</p> : null}
  </section>;
}

function Info({ label, value }: { label: string; value: string }) {
  return <div><span>{label}</span><strong>{value}</strong></div>;
}

function ProposalList({ title, values }: { title: string; values: string[] }) {
  return <section className="insight-section"><h3>{title}</h3>{values.length
    ? <ul className="insight-list">{values.map((value, index) => <li key={`${title}-${index}`}>{value}</li>)}</ul>
    : <p className="studio-note">未提供。</p>}</section>;
}

function messageOf(reason: unknown, fallback: string) {
  return reason instanceof Error && reason.message ? reason.message : fallback;
}
