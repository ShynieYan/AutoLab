export function parameterRows(parameters: Record<string, unknown>): Array<{ name: string; value: string }> {
  return Object.entries(parameters).map(([name, value]) => ({ name, value: parameterValue(value) }));
}

export function parameterValue(value: unknown): string {
  if (value === null || value === undefined) return "未设置";
  if (typeof value === "boolean") return value ? "是" : "否";
  if (Array.isArray(value)) return value.length ? value.map(parameterValue).join("、") : "空列表";
  if (typeof value === "object") return "复合参数（请在运行审计中查看）";
  return String(value);
}

