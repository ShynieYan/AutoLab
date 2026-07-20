import { Bot } from "lucide-react";
import { agentStatusLabel, roundEndReasonLabel, stopReasonLabel } from "../agent/agentPresentation";
import type { AgentSessionDetail } from "../../types/p0";

export function AgentRunContextCard({ detail, runId }: { detail: AgentSessionDetail; runId: string }) {
  const round = detail.rounds.find((item) => item.run_id === runId);
  if (!round) return null;
  return <section className="studio-panel agent-run-context">
    <div className="studio-section-heading"><div><span className="studio-kicker">自主优化实验来源</span><h2>Agent Session · Round {round.round_number}</h2></div><Bot size={20} /></div>
    <div className="studio-metric-strip">
      <Metric label="Session" value={detail.session.session_id} />
      <Metric label="状态" value={agentStatusLabel(detail.session.status)} />
      <Metric label="本轮目标" value={round.round_objective} />
      <Metric label="本轮结论" value={roundEndReasonLabel(round.end_reason)} />
      <Metric label="是否晋升" value={round.became_current_best ? "已晋升为当前最佳" : "未晋升"} />
      <Metric label="Session停止原因" value={stopReasonLabel(detail.session.stop_resolution?.primary_reason)} />
    </div>
    <p className="studio-note">本结果由授权范围内的规则型Agent产生；具体Decision、Action和Lineage请返回自主优化实验页面查看。</p>
  </section>;
}
function Metric({ label, value }: { label: string; value: string }) { return <div className="studio-metric"><span>{label}</span><strong>{value}</strong></div>; }
