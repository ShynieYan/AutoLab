import type { LLMSettings } from "../../types/p0";

export type AgentOptimizationMode = LLMSettings["agent_optimization_mode"];

export function agentModeLabel(
  value: LLMSettings["agent_mode_effective"] | AgentOptimizationMode | undefined,
): string {
  if (value === "llm_guided") return "DeepSeek 辅助自动优化";
  if (value === "rule_fallback") return "规则自动优化（已发生规则回退）";
  return "规则自动优化";
}

export function providerConnectionLabel(
  value: LLMSettings["last_connection_status"] | undefined,
): string {
  if (value === "available") return "连接可用";
  if (value === "unavailable") return "连接不可用";
  if (value === "untested") return "尚未测试";
  return "读取中";
}

export function fallbackNotice(
  settings: LLMSettings | null,
  selectedMode: AgentOptimizationMode,
): string | null {
  if (selectedMode !== "llm_guided" || !settings) return null;
  if (settings.agent_optimization_mode !== "llm_guided") {
    return "DeepSeek 辅助自动优化尚未保存，因此当前仍使用规则自动优化。";
  }
  if (
    settings.provider_type === "disabled"
    || !settings.enabled
    || !settings.model.trim()
  ) {
    return "DeepSeek 尚未完整配置，当前已使用规则自动优化。";
  }
  if (settings.last_connection_status === "unavailable") {
    return settings.last_connection_error
      ? `DeepSeek 连接不可用，当前已使用规则自动优化。原因：${settings.last_connection_error}`
      : "DeepSeek 连接不可用，当前已使用规则自动优化。";
  }
  if (
    settings.agent_mode_effective === "rule_fallback"
    || settings.effective_mode === "rule_fallback"
  ) {
    return "DeepSeek 辅助自动优化当前无法生效，系统已回退为规则自动优化。";
  }
  if (settings.last_connection_status !== "available") {
    return "DeepSeek 尚未通过连接测试，当前已使用规则自动优化。";
  }
  if (
    settings.agent_mode_effective !== "llm_guided"
    || settings.effective_mode !== "llm"
  ) {
    return "DeepSeek 辅助自动优化当前无法生效，系统已使用规则自动优化。";
  }
  return null;
}
