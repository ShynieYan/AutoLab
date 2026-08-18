import { Database, RefreshCcw, ShieldCheck, Trash2 } from "lucide-react";
import { useEffect, useState } from "react";
import { executeWorkspaceCleanup, getLLMSettings, getWorkspaceInventory, previewWorkspaceCleanup, saveLLMSettings, testLLMConnection } from "../api/client";
import { PageHeader } from "../components/PageHeader";
import {
  agentModeLabel,
  fallbackNotice,
  providerConnectionLabel,
} from "../components/settings/settingsPresentation";
import type { LLMSettings, WorkspaceCleanupPlan, WorkspaceInventory } from "../types/p0";

type LLMForm = {
  provider_type: string; base_url: string; model: string; api_key: string;
  timeout_seconds: number; enabled: boolean; privacy_mode: boolean;
  agent_optimization_mode: "rule_based" | "llm_guided";
};

export function SettingsPage() {
  const [inventory, setInventory] = useState<WorkspaceInventory | null>(null);
  const [plan, setPlan] = useState<WorkspaceCleanupPlan | null>(null);
  const [llm, setLlm] = useState<LLMSettings | null>(null);
  const [form, setForm] = useState<LLMForm>({ provider_type: "disabled", base_url: "", model: "", api_key: "", timeout_seconds: 30, enabled: false, privacy_mode: true, agent_optimization_mode: "rule_based" });
  const [message, setMessage] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function load() {
    setBusy(true);
    try {
      const [workspace, settings] = await Promise.all([getWorkspaceInventory(), getLLMSettings()]);
      setInventory(workspace); setLlm(settings);
      setForm({ provider_type: settings.provider_type, base_url: settings.base_url, model: settings.model, api_key: "", timeout_seconds: settings.timeout_seconds, enabled: settings.enabled, privacy_mode: settings.privacy_mode, agent_optimization_mode: settings.agent_optimization_mode });
    } catch (error) { setMessage(error instanceof Error ? error.message : "设置读取失败，请确认后端服务可用后重试。"); }
    finally { setBusy(false); }
  }
  useEffect(() => { void load(); }, []);

  async function save() {
    setBusy(true); setMessage(null);
    try {
      const value = await saveLLMSettings({ ...form, api_key: form.api_key || undefined });
      setLlm(value); setForm((current) => ({ ...current, api_key: "" }));
      setMessage(value.agent_mode_effective === "rule_fallback" ? "LLM 当前不可用，DeepSeek 辅助模式将安全回退为规则自动优化。" : "Agent 优化模式与 LLM 设置已保存。");
    } catch (error) { setMessage(error instanceof Error ? error.message : "保存失败"); }
    finally { setBusy(false); }
  }
  async function test() {
    setBusy(true);
    try { const value = await testLLMConnection(); setLlm(value); setMessage(value.last_connection_status === "available" ? "连接测试成功。" : "连接不可用，将回退规则自动优化。"); }
    catch (error) { setMessage(error instanceof Error ? error.message : "连接测试失败"); }
    finally { setBusy(false); }
  }
  async function preview() { setBusy(true); try { setPlan(await previewWorkspaceCleanup(30)); } finally { setBusy(false); } }
  async function execute() { if (!plan) return; setBusy(true); try { const result = await executeWorkspaceCleanup(plan.cleanup_id); setMessage(`已删除 ${result.deleted_file_count} 个文件。`); setPlan(null); await load(); } finally { setBusy(false); } }

  const fallbackMessage = fallbackNotice(llm, form.agent_optimization_mode);
  return <section className="page-stack studio-page settings-page core-console-page">
    <PageHeader title="工作区设置" description="配置 Agent 自动优化模式、LLM 安全接入与本地工作区治理。" />
    {message ? <div className="alert warning">{message}</div> : null}
    <section className="studio-panel settings-mode-panel">
      <div className="studio-section-heading"><div><span className="studio-kicker">Agent Optimization</span><h2>Agent 优化模式</h2></div><ShieldCheck/></div>
      <div className={`studio-alert ${llm?.agent_mode_effective === "llm_guided" ? "success" : "warning"}`} role="status">
        <strong>当前实际生效：{llm ? agentModeLabel(llm.agent_mode_effective) : "正在读取"}</strong>
      </div>
      <div className="detail-fact-grid settings-mode-grid" role="radiogroup" aria-label="Agent 优化模式">
        <label className="advisor-change"><input type="radio" name="agent-mode" checked={form.agent_optimization_mode === "rule_based"} onChange={() => setForm({ ...form, agent_optimization_mode: "rule_based" })}/><span><strong>规则自动优化</strong><small>使用 AutoLab 内置规则进行自动优化，不调用 DeepSeek。</small></span></label>
        <label className="advisor-change"><input type="radio" name="agent-mode" checked={form.agent_optimization_mode === "llm_guided"} onChange={() => setForm({ ...form, agent_optimization_mode: "llm_guided" })}/><span><strong>DeepSeek 辅助自动优化</strong><small>运行过程中调用 DeepSeek 生成优化建议。建议通过系统安全检查和执行能力检查后，才可能被 Agent 自动采纳。</small></span></label>
      </div>
      <p className="studio-note">DeepSeek 不作为结果解读助手单独展示；它仅作为自动优化过程中的建议来源和审计证据。</p>
      <p className="studio-note">用户选择：{agentModeLabel(form.agent_optimization_mode)}</p>
      <p className="studio-note">Provider / Model / 连接状态：{llm?.provider_type ?? "未读取"} / {llm?.model || "未配置"} / {providerConnectionLabel(llm?.last_connection_status)}</p>
      {fallbackMessage ? <div className="studio-alert warning" role="alert">{fallbackMessage}</div> : null}
    </section>
    <section className="studio-panel settings-connection-panel">
      <div className="studio-section-heading"><div><span className="studio-kicker">LLM 设置</span><h2>安全接入与规则回退</h2></div><ShieldCheck/></div>
      <div className="detail-fact-grid settings-connection-grid">
        <label>服务类型<select value={form.provider_type} onChange={(event) => setForm({ ...form, provider_type: event.target.value })}><option value="disabled">Disabled / Rule-only</option><option value="openai_compatible">OpenAI Compatible</option><option value="ollama">Ollama</option><option value="deepseek_glm">DeepSeek / GLM Compatible</option></select></label>
        <label>服务地址（Base URL）<input value={form.base_url} onChange={(event) => setForm({ ...form, base_url: event.target.value })}/></label>
        <label>模型名称<input value={form.model} onChange={(event) => setForm({ ...form, model: event.target.value })}/></label>
        <label>API Key<input type="password" placeholder={llm?.api_key_configured ? "已配置（留空保持不变）" : "输入 API Key"} value={form.api_key} onChange={(event) => setForm({ ...form, api_key: event.target.value })}/></label>
        <label>超时时间（秒）<input type="number" min="1" max="120" value={form.timeout_seconds} onChange={(event) => setForm({ ...form, timeout_seconds: Number(event.target.value) })}/></label>
        <label><input type="checkbox" checked={form.enabled} onChange={(event) => setForm({ ...form, enabled: event.target.checked })}/> 启用 LLM</label>
        <label><input type="checkbox" checked={form.privacy_mode} disabled readOnly/> 隐私保护模式（强制开启）</label>
      </div>
      {llm?.last_connection_error ? <p className="studio-note">最近连接失败：{llm.last_connection_error}</p> : null}
      <div className="studio-actions"><button className="primary-button" disabled={busy} onClick={() => void save()}>保存设置</button><button className="secondary-button" disabled={busy || !llm} onClick={() => void test()}>测试已保存配置</button></div>
    </section>
    <section className="studio-panel settings-privacy-panel">
      <div className="studio-section-heading"><div><span className="studio-kicker">Privacy Boundary</span><h2>隐私边界与 Agent 权限</h2></div><ShieldCheck/></div>
      <p className="studio-note">不会发送原始 CSV 行、模型文件、密钥、本地路径或完整日志。</p>
      <div className="studio-alert"><strong>不可修改项</strong><p>LLM 不能修改目标字段；DeepSeek 不能修改 Target / Group / Metric / Validation，也不能增加总预算。</p></div>
    </section>
    <section className="studio-panel"><div className="studio-section-heading"><div><span className="studio-kicker">Workspace 治理</span><h2>本地数据占用</h2></div><Database/></div><p className="studio-note">{inventory?.retention_policy ?? "正在读取…"}</p><div className="studio-metric-strip"><Metric label="文件总数" value={inventory?.total_file_count ?? "-"}/><Metric label="总占用" value={formatBytes(inventory?.total_size_bytes ?? 0)}/></div><div className="studio-actions"><button className="secondary-button" disabled={busy} onClick={() => void load()}><RefreshCcw size={16}/>刷新</button><button className="secondary-button" disabled={busy} onClick={() => void preview()}><Trash2 size={16}/>预览清理</button></div></section>
    {plan ? <section className="studio-panel settings-danger-panel"><h2>安全清理预览</h2><p>{plan.deletable_file_count} 个文件，{formatBytes(plan.deletable_size_bytes)}</p><button className="secondary-button danger-button" disabled={busy || !plan.deletable_file_count} onClick={() => void execute()}>确认清理</button></section> : null}
  </section>;
}

function Metric({ label, value }: { label: string; value: string | number }) { return <div className="studio-metric"><span>{label}</span><strong>{value}</strong></div>; }
function formatBytes(value: number) { return value < 1024 ? `${value} B` : value < 1024 ** 2 ? `${(value / 1024).toFixed(1)} KB` : `${(value / 1024 ** 2).toFixed(1)} MB`; }
