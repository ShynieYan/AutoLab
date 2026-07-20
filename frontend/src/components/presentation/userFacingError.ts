export type UserFacingError = {
  message: string;
  nextStep?: string;
};

export function userFacingError(error: unknown, fallback: string): UserFacingError {
  const raw = error instanceof Error ? error.message : String(error ?? "");
  return describeTechnicalMessage(raw, fallback);
}

export function describeTechnicalMessage(raw: string, fallback = "操作未完成，请稍后重试。"): UserFacingError {
  const normalized = raw.toLowerCase();
  if (normalized.includes("no executable models remain")) {
    return {
      message: "当前方案中的候选模型均未通过执行前检查。",
      nextStep: "请返回实验设置，恢复默认模型，并关闭过严的部署约束或提高模型文件大小上限后重新生成方案。"
    };
  }
  if (normalized.includes("invalid classes inferred") || (normalized.includes("expected:") && normalized.includes("got:"))) {
    return { message: "该模型未能识别当前分类标签格式。", nextStep: "请使用新建实验重新运行；AutoLab 会统一编码分类标签。若仍出现，请记录 Run 编号以检查运行服务版本。" };
  }
  if (normalized.includes("failed to fetch") || normalized.includes("networkerror")) {
    return { message: "暂时无法连接 AutoLab 服务。", nextStep: "请确认服务已启动并检查网络连接，然后重试。" };
  }
  if (normalized.includes("timed out") || normalized.includes("aborterror")) {
    return { message: "服务响应超时，本次操作未完成。", nextStep: "请稍后重试；若持续出现，请检查后端服务状态。" };
  }
  if (/request failed:\s*4\d\d/.test(normalized)) {
    return { message: "当前输入或配置未通过检查。", nextStep: "请检查页面中标记的必填项与约束设置后重试。" };
  }
  if (/request failed:\s*5\d\d/.test(normalized)) {
    return { message: "AutoLab 服务暂时无法完成该操作。", nextStep: "请保留当前页面并稍后重试。" };
  }
  return { message: fallback };
}

export function formatUserFacingError(error: unknown, fallback: string) {
  const result = userFacingError(error, fallback);
  return result.nextStep ? `${result.message} ${result.nextStep}` : result.message;
}
