export type RunRecordSection = {
  title: string;
  values: Record<string, unknown>;
};

export type RunRecordExport = {
  schema_version: "1.0";
  record_type: "experiment_run_record";
  exported_at: string;
  sections: RunRecordSection[];
  advanced_evidence?: Record<string, unknown>;
};

export type RecordCompleteness = "完整" | "部分缺失" | "证据不足" | "记录不可用";

export type RecordCompletenessInput = {
  runAvailable: boolean;
  confirmedPlanAvailable: boolean;
  fieldSourceAndLockAvailable: boolean;
  executionModelsAvailable: boolean;
  validationAvailable: boolean;
  runStatusAvailable: boolean;
  logsAvailable: boolean;
  bestModelRecordAvailable: boolean;
  agentRecordAvailable: boolean;
  agentRecordRequired?: boolean;
  deliveryRecordAvailable?: boolean;
  keyEvidenceMissingCount: number;
  keyEvidenceMissingItems?: string[];
};

export type RecordAreaStatus = "完整" | "部分缺失" | "证据不足" | "不适用";

export type RecordCompletenessAssessment = {
  status: RecordCompleteness;
  reasons: string[];
  missingItems: string[];
  summary: string;
  nextStep: string;
  areas: {
    run: RecordAreaStatus;
    plan: RecordAreaStatus;
    agent: RecordAreaStatus;
    delivery: RecordAreaStatus;
  };
};

export function assessRecordCompleteness(input: RecordCompletenessInput): RecordCompletenessAssessment {
  const agentRequired = input.agentRecordRequired ?? true;
  const deliveryAvailable = input.deliveryRecordAvailable ?? true;
  if (!input.runAvailable) {
    const missingItems = ["缺少最基本的 Run 运行记录，当前记录无法用于审计。"];
    return {
      status: "记录不可用",
      reasons: missingItems,
      missingItems,
      summary: "当前缺少最基本的运行记录，无法形成可信的审计结论。",
      nextStep: "请返回实验中心确认运行是否存在，或重新执行实验。",
      areas: {
        run: "证据不足",
        plan: input.confirmedPlanAvailable ? "完整" : "证据不足",
        agent: agentRequired ? (input.agentRecordAvailable ? "完整" : "证据不足") : "不适用",
        delivery: deliveryAvailable ? "完整" : "部分缺失"
      }
    };
  }
  const runReasons = [
    !input.executionModelsAvailable && "缺少实际执行模型记录，无法确认系统实际运行范围。",
    !input.validationAvailable && "缺少 Validation 记录，无法确认本次实验的验证口径。",
    !input.runStatusAvailable && "缺少运行状态，无法确认本次实验是否完成。",
    !input.logsAvailable && "缺少关键运行日志，无法排查主要执行过程。"
  ].filter(Boolean) as string[];
  const planReasons = [
    !input.confirmedPlanAvailable && "缺少 Confirmed Plan，无法完整核对用户确认设置。",
    !input.fieldSourceAndLockAvailable && "字段来源或锁定信息不完整，因此不标记为完整。",
  ].filter(Boolean) as string[];
  const partialReasons = [
    !input.bestModelRecordAvailable && "最佳模型记录不完整。",
    agentRequired && !input.agentRecordAvailable && "未关联 Agent 优化记录，无法展示完整优化过程。",
    !deliveryAvailable && "实验交付记录不完整。",
    input.keyEvidenceMissingCount > 0
      && !(input.keyEvidenceMissingItems?.length)
      && "部分关键证据字段缺失。",
    ...(input.keyEvidenceMissingItems ?? [])
  ].filter(Boolean) as string[];
  const missingItems = [...runReasons, ...planReasons, ...partialReasons];
  const evidenceInsufficient = runReasons.length > 0
    || !input.confirmedPlanAvailable
    || input.keyEvidenceMissingCount >= 3;
  const status: RecordCompleteness = evidenceInsufficient
    ? "证据不足"
    : missingItems.length
      ? "部分缺失"
      : "完整";
  const summary = status === "完整"
    ? "运行、方案、Agent 与交付记录均满足当前完整度要求。"
    : status === "证据不足"
      ? "本次实验可查看部分运行记录，但关键运行或方案证据不足，因此不标记为完整。"
      : "核心运行记录可用，但部分方案来源、Agent 或交付记录不完整。";
  const nextStep = status === "完整"
    ? "可继续查看高级证据或下载运行记录。"
    : !input.confirmedPlanAvailable
      ? "该历史实验无法补齐 Confirmed Plan；后续实验请在确认方案后再运行。"
      : !input.fieldSourceAndLockAvailable
        ? "请查看高级证据确认字段来源与锁定信息；无法确认时不要将记录标记为完整。"
        : "请查看下方缺失项和高级证据，确认其是否影响审计或复现。";
  return {
    status,
    reasons: missingItems,
    missingItems,
    summary,
    nextStep,
    areas: {
      run: runReasons.length ? "证据不足" : "完整",
      plan: !input.confirmedPlanAvailable ? "证据不足" : !input.fieldSourceAndLockAvailable ? "部分缺失" : "完整",
      agent: agentRequired ? (input.agentRecordAvailable ? "完整" : "部分缺失") : "不适用",
      delivery: deliveryAvailable ? "完整" : "部分缺失"
    }
  };
}

export function structuredRecordValue(value: number | null | undefined, relatedLogsAvailable: boolean): number | string {
  if (typeof value === "number" && Number.isFinite(value)) return value;
  return relatedLogsAvailable
    ? "未在运行记录中结构化保存，可在高级证据中查看相关日志。"
    : "未记录";
}

export function deliveryRecordStatus(value: { status?: string | null; error?: string | null; error_message?: string | null } | null | undefined): string {
  if (!value) return "未生成";
  if (value.error || value.error_message || value.status === "failed") return "生成失败";
  if (["missing", "missing_file", "file_missing"].includes(value.status ?? "")) return "文件缺失";
  if (["validation_failed", "invalid"].includes(value.status ?? "")) return "校验失败";
  return "已生成";
}

function printable(value: unknown): string {
  if (value === null || value === undefined || value === "") return "未记录";
  if (Array.isArray(value)) return value.length ? value.map(printable).join("；") : "无";
  if (typeof value === "object") return JSON.stringify(value);
  return String(value);
}

export function runRecordMarkdown(record: RunRecordExport): string {
  const lines = [
    "# 实验运行记录",
    "",
    `- 导出时间：${record.exported_at}`,
    `- 记录类型：${record.record_type}`,
    ""
  ];
  for (const section of record.sections) {
    lines.push(`## ${section.title}`, "");
    for (const [label, value] of Object.entries(section.values)) {
      lines.push(`- ${label}：${printable(value)}`);
    }
    lines.push("");
  }
  return lines.join("\n");
}

export function downloadRunRecord(runId: string, format: "markdown" | "json", record: RunRecordExport): void {
  const markdown = format === "markdown";
  const body = markdown ? runRecordMarkdown(record) : JSON.stringify(record, null, 2);
  const url = URL.createObjectURL(new Blob([body], {
    type: markdown ? "text/markdown;charset=utf-8" : "application/json;charset=utf-8"
  }));
  const link = document.createElement("a");
  link.href = url;
  link.download = `${runId}-run-record.${markdown ? "md" : "json"}`;
  link.click();
  URL.revokeObjectURL(url);
}
