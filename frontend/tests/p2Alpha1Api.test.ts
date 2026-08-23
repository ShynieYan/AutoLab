import assert from "node:assert/strict";
import test from "node:test";
import { readFileSync } from "node:fs";
import { createAlgorithmReport, createDeploymentCodePreview, getDeploymentCodePreviews, getLLMSettings, getRunAlgorithmReports, saveLLMSettings, testLLMConnection } from "../src/api/client.ts";

test("P2 Alpha-1 客户端保留受控 LLM、报告和 Preview API", async (context) => {
  const originalFetch=globalThis.fetch; context.after(()=>{globalThis.fetch=originalFetch});
  const calls:Array<{url:string;method?:string;body?:string}> = [];
  globalThis.fetch=async(input,init)=>{calls.push({url:String(input),method:init?.method,body:String(init?.body??"")});return new Response(JSON.stringify({provider_type:"disabled",base_url:"",model:"",api_key_configured:false,timeout_seconds:30,enabled:false,privacy_mode:true,last_connection_status:"untested",last_connection_error:null,updated_at:"2026-01-01",effective_mode:"rule",report_id:"report_1",preview_id:"preview_1",limitations:[],files:[]}),{status:200,headers:{"Content-Type":"application/json"}})};
  await getLLMSettings();
  await saveLLMSettings({provider_type:"disabled",base_url:"",model:"",timeout_seconds:30,enabled:false,privacy_mode:true});
  await testLLMConnection();
  await createAlgorithmReport("run/1");
  await getRunAlgorithmReports("run/1");
  await createDeploymentCodePreview("export/1","both");
  await getDeploymentCodePreviews("export/1");
  assert.deepEqual(calls.map(x=>x.url),["/api/settings/llm","/api/settings/llm","/api/settings/llm/test-connection","/api/runs/run%2F1/reports","/api/runs/run%2F1/reports","/api/exports/export%2F1/code-preview","/api/exports/export%2F1/code-previews"]);
  assert.equal(calls[1].method,"POST"); assert.equal(calls[2].method,"POST"); assert.match(calls[3].body??"",/"format":"html"/); assert.match(calls[5].body??"",/"target":"both"/);
});

test("P2 页面保留安全边界、实验报告和交付能力", () => {
  const settings=readFileSync(new URL("../src/pages/SettingsPage.tsx",import.meta.url),"utf8");
  const detail=readFileSync(new URL("../src/pages/ExperimentDetailPage.tsx",import.meta.url),"utf8");
  assert.match(settings,/不会发送原始 CSV 行/);
  assert.match(settings,/不能修改目标字段/);
  assert.match(settings,/fallbackNotice/);
  assert.doesNotMatch(settings,/LLM 不可用，已回退规则模式/);
  assert.match(detail,/请先创建模型交付包，再生成部署代码预览（Preview）/);
  assert.match(detail,/SHA-256/);
  assert.match(detail,/限制说明/);
  assert.match(detail,/报告只整理后端已保存的模型性能、训练耗时、评估与证据/);
  assert.match(detail,/历史报告/);
  assert.match(detail,/历史部署代码预览（Preview）/);
});
