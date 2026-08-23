import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";

const results = readFileSync(new URL("../src/pages/ExperimentResultPage.tsx", import.meta.url), "utf8");
const client = readFileSync(new URL("../src/api/client.ts", import.meta.url), "utf8");

test("model package card exposes controlled download and delivery status", () => {
  for (const text of ["下载模型交付包", "未生成", "已生成", "文件缺失", "校验失败", "生成失败"]) {
    assert.match(results, new RegExp(text));
  }
  assert.match(results, /file_size_kb/);
  assert.match(results, /packageValid/);
  assert.doesNotMatch(results, /modelExport\.package_path/);
});

test("delivery states and next steps are written in product-facing Chinese", () => {
  for (const text of [
    "尚未创建模型交付包，请先创建后再下载或进行部署验证",
    "系统保留了模型包记录，但文件已不存在，请重新生成模型交付包",
    "模型包文件可能被修改或损坏，请重新生成后再下载",
    "模型交付包生成失败，请查看运行记录与审计中的运行证据",
    "证据不足",
    "目标设备待验证",
  ]) assert.match(results, new RegExp(text));
});

test("disabled delivery actions expose a reason", () => {
  assert.match(results, /disabled=\{busy \|\| !packageValid\}/);
  assert.match(results, /title=\{packageValid \? "下载受控 ZIP 模型交付包" : blockedReason\}/);
  assert.match(results, /title=\{packageValid \? "运行模型包完整性和本地主机验证" : blockedReason\}/);
  assert.match(results, /title=\{!packageValid \? blockedReason : "请先生成部署代码预览（Preview）"\}/);
});

test("deployment validation and Preview state their safety boundaries", () => {
  assert.match(results, /当前部署验证仅代表模型包完整性和本地主机验证，不代表目标医疗设备验证通过，也不代表可以直接量产/);
  assert.match(results, /本地主机推理耗时 P50/);
  assert.match(results, /不支持 \/ 证据不足/);
  assert.match(results, /部署代码预览（Preview）是帮助理解模型输入输出和接入方式的草案，不是生产级 C\/C\+\+ 代码，未经过目标设备编译和验证/);
  assert.match(results, /参考调用示例/);
  assert.match(results, /接口草案/);
  assert.match(results, /下载代码预览包/);
});

test("technical package evidence is collapsed by default", () => {
  assert.match(results, /<details className="audit-raw-logs"><summary>高级信息与完整性证据<\/summary>/);
  assert.match(results, /<summary>Manifest JSON<\/summary>/);
  assert.match(results, /完整 checksum/);
  assert.match(results, /生成器版本/);
});

test("report entry only generates structured HTML and keeps safety limitations", () => {
  assert.match(results, /生成 HTML 实验报告/);
  assert.match(results, /HTML（可离线打开）/);
  assert.match(results, /模型性能、训练耗时、评估与证据/);
  assert.doesNotMatch(results, /生成 Markdown|生成 JSON 证据包/);
  assert.match(results, /实验报告不是临床有效性报告、法规合规报告或目标设备测试报告/);
});

test("download client uses run and package identifiers instead of a local path", () => {
  assert.match(client, /delivery\/model-packages\/\$\{encodeURIComponent\(exportId\)\}\/download/);
  assert.doesNotMatch(client, /downloadModelPackage[\s\S]{0,500}package_path/);
});
