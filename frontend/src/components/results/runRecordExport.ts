export type RunRecordSection = {
  title: string;
  values: Record<string, unknown>;
};

export type RunRecordExport = {
  schema_version: "1.0";
  record_type: "experiment_run_record";
  exported_at: string;
  sections: RunRecordSection[];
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
  keyEvidenceMissingCount: number;
};

export function assessRecordCompleteness(input: RecordCompletenessInput): { status: RecordCompleteness; reasons: string[] } {
  if (!input.runAvailable) {
    return { status: "记录不可用", reasons: ["缺少最基本的 Run 运行记录，当前记录无法用于审计。"] };
  }
  const criticalReasons = [
    !input.confirmedPlanAvailable && "缺少 Confirmed Plan，无法完整核对用户确认设置。",
    !input.executionModelsAvailable && "缺少实际执行模型记录，无法确认系统实际运行范围。",
    !input.validationAvailable && "缺少 Validation 记录，无法确认本次实验的验证口径。",
    !input.runStatusAvailable && "缺少运行状态，无法确认本次实验是否完成。",
    !input.logsAvailable && "缺少关键运行日志，无法排查主要执行过程。"
  ].filter(Boolean) as string[];
  if (criticalReasons.length || input.keyEvidenceMissingCount >= 3) {
    return { status: "证据不足", reasons: criticalReasons };
  }
  const partialReasons = [
    !input.fieldSourceAndLockAvailable && "字段来源或锁定信息不完整，因此不标记为完整。",
    !input.bestModelRecordAvailable && "最佳模型记录不完整。",
    !input.agentRecordAvailable && "未关联 Agent 优化记录，无法展示完整优化过程。",
    input.keyEvidenceMissingCount > 0 && "部分关键证据字段缺失。"
  ].filter(Boolean) as string[];
  return partialReasons.length
    ? { status: "部分缺失", reasons: partialReasons }
    : { status: "完整", reasons: [] };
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
