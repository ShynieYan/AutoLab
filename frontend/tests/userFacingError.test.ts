import assert from "node:assert/strict";
import test from "node:test";

import { describeTechnicalMessage, formatUserFacingError } from "../src/components/presentation/userFacingError.ts";

test("编译器模型过滤异常转换为中文原因和恢复动作", () => {
  const result = describeTechnicalMessage("No executable models remain after compiler filtering for task: classification");
  assert.equal(result.message, "当前方案中的候选模型均未通过执行前检查。");
  assert.match(result.nextStep || "", /恢复默认模型/);
  assert.doesNotMatch(`${result.message}${result.nextStep}`, /No executable models/);
});

test("网络错误不直接泄漏英文异常", () => {
  const result = formatUserFacingError(new Error("Failed to fetch"), "操作失败");
  assert.match(result, /无法连接 AutoLab 服务/);
  assert.doesNotMatch(result, /Failed to fetch/);
});
