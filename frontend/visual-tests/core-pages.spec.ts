import { expect, test, type Page, type Route } from "@playwright/test";

import {
  agentSessionFixture,
  agentSessionId,
  failedRunStatusFixture,
  comparisonFixture,
  historyFixture,
  historyDetailFixture,
  designSnapshotFixture,
  evaluationArtifactFixture,
  largeEvaluationArtifactFixture,
  llmFixture,
  navigationFixture,
  resultFixture,
  reportFixture,
  runningRunStatusFixture,
  runStatusFixture,
  setupSessionFixture,
  summaryFixture,
  visualRunId,
  workspaceFixture,
} from "./fixtures";

async function json(route: Route, value: unknown, status = 200) {
  await route.fulfill({ status, contentType: "application/json", body: JSON.stringify(value) });
}

async function installFixedApi(page: Page) {
  const evaluationAttempts = new Map<string, number>();
  await page.route("**/api/**", async (route) => {
    const url = new URL(route.request().url());
    const path = url.pathname;
    if (!path.startsWith("/api/")) return route.continue();
    if (path === "/api/experiments/navigation-summary") return json(route, navigationFixture);
    if (path === "/api/experiments") {
      const status = url.searchParams.get("status");
      if (status) {
        const items = historyFixture.items.slice(0, 2).map((item) => ({ ...item, status, best_model: status === "completed" ? item.best_model : null, best_model_display_name: status === "completed" ? item.best_model_display_name : null, best_score: status === "completed" ? item.best_score : null }));
        return json(route, { ...historyFixture, items, total: items.length });
      }
      return json(route, historyFixture);
    }
    if (path === "/api/experiments/compare") return json(route, comparisonFixture);
    if (path === `/api/experiments/${visualRunId}`) return json(route, historyDetailFixture);
    if (path === `/api/experiments/${visualRunId}/design-snapshot`) return json(route, designSnapshotFixture);
    if (path === "/api/settings/llm") return json(route, llmFixture);
    if (path === "/api/workspace/inventory") return json(route, workspaceFixture);
    if (path === `/api/run/${visualRunId}`) return json(route, runStatusFixture);
    if (path === `/api/agent/sessions/${agentSessionId}`) return json(route, agentSessionFixture);
    if (/^\/api\/run\/agent-run-[12]$/.test(path)) {
      const runId = path.endsWith("1") ? "agent-run-1" : "agent-run-2";
      return json(route, {
        ...runStatusFixture,
        run_id: runId,
        logs: runStatusFixture.log_lines,
        current_model: runId === "agent-run-1" ? "baseline_logistic_regression" : "optimized_gradient_boosting",
      });
    }
    if (path === `/api/run/${visualRunId}/result`) return json(route, resultFixture);
    if (path === `/api/run/${visualRunId}/summary`) return json(route, summaryFixture);
    const evaluationMatch = path.match(new RegExp(`^/api/run/${visualRunId}/evaluation/([^/]+)$`));
    if (evaluationMatch) {
      const modelId = decodeURIComponent(evaluationMatch[1]);
      const attempts = (evaluationAttempts.get(modelId) ?? 0) + 1;
      evaluationAttempts.set(modelId, attempts);
      if (modelId === "gradient_boosting") return json(route, largeEvaluationArtifactFixture);
      if (modelId === "logistic_regression" && attempts === 1) return json(route, { detail: "视觉回归模拟的首次加载失败。" }, 500);
      return json(route, {
        ...evaluationArtifactFixture,
        model_id: modelId,
        artifact: { ...evaluationArtifactFixture.artifact, model_id: modelId },
      });
    }
    if (path === "/api/settings/model-capabilities") return json(route, { items: [] });
    if (path === `/api/runs/${visualRunId}/reports`) return json(route, route.request().method() === "POST" ? reportFixture : [reportFixture]);
    if (path.endsWith("/reports") || path.endsWith("/exports") || path.endsWith("/suggestions") || path.endsWith("/code-previews")) return json(route, []);
    if (path.includes("reproducibility-manifest") || path.includes("deployment-validation")) return json(route, { detail: "视觉回归固定数据未提供该高级证据。" }, 404);
    return json(route, { detail: `未配置的视觉回归接口：${path}` }, 404);
  });
}

async function openFixture(page: Page) {
  const pageErrors: string[] = [];
  page.on("pageerror", (error) => pageErrors.push(error.message));
  await installFixedApi(page);
  await page.addInitScript((session) => {
    localStorage.clear();
    localStorage.setItem("autolab.setup-v2.session", JSON.stringify(session));
  }, setupSessionFixture);
  await page.goto("/");
  await page.waitForTimeout(250);
  if (!(await page.locator(".app-shell").count())) {
    throw new Error(`视觉回归页面未挂载：${pageErrors.join(" | ") || (await page.locator("body").innerText())}`);
  }
}

async function assertStablePage(page: Page, heading: RegExp) {
  await expect(page.getByRole("heading", { level: 1, name: heading })).toBeVisible();
  await assertNoPageOverflow(page);
  await expect(page).toHaveScreenshot({ fullPage: true });
}

async function assertNoPageOverflow(page: Page) {
  const overflow = await page.evaluate(() => ({
    documentWidth: document.documentElement.scrollWidth,
    viewportWidth: window.innerWidth,
    offenders: [...document.querySelectorAll("body *")]
      .filter((node) => node.getBoundingClientRect().right > window.innerWidth + 1 || (node as HTMLElement).scrollWidth > (node as HTMLElement).clientWidth + 1)
      .sort((left, right) => ((right as HTMLElement).scrollWidth - (right as HTMLElement).clientWidth) - ((left as HTMLElement).scrollWidth - (left as HTMLElement).clientWidth))
      .slice(0, 24)
      .map((node) => ({ tag: node.tagName.toLowerCase(), className: node.getAttribute("class") ?? "", right: Math.round(node.getBoundingClientRect().right), clientWidth: (node as HTMLElement).clientWidth, scrollWidth: (node as HTMLElement).scrollWidth, overflowX: getComputedStyle(node).overflowX })),
  }));
  expect(overflow.documentWidth, JSON.stringify(overflow.offenders)).toBeLessThanOrEqual(overflow.viewportWidth);
}

async function openEvaluation(page: Page) {
  await page.getByText("结果", { exact: true }).first().click();
  await page.getByRole("tab", { name: "模型评估" }).click();
  await expect(page.getByRole("heading", { name: "分类报告" })).toBeVisible();
}

test.beforeEach(async ({ page }) => {
  await openFixture(page);
});

test("实验设计", async ({ page }) => {
  await page.getByText("实验设计", { exact: true }).first().click();
  await assertStablePage(page, /查看实验设计/);
});

test("详细方案", async ({ page }) => {
  await page.getByText("详细方案", { exact: true }).first().click();
  await assertStablePage(page, /检查实验方案/);
});

test("运行", async ({ page }) => {
  await expect(page.locator("details.run-evidence-hub")).not.toHaveAttribute("open", "");
  await expect(page.getByRole("button", { name: "查看实验结果" })).toHaveCount(1);
  await assertStablePage(page, /实验已完成/);
});

test("单次运行中", async ({ page }) => {
  await page.route(`**/api/run/${visualRunId}`, (route) => json(route, { ...runningRunStatusFixture, logs: runningRunStatusFixture.log_lines }));
  await page.goto(`/#/experiments/${visualRunId}/audit`);
  await expect(page.getByRole("heading", { level: 1, name: /实验正在执行/ })).toBeVisible();
  await expect(page.locator("details.run-evidence-hub")).not.toHaveAttribute("open", "");
  await expect(page.getByRole("button", { name: "查看实验结果" })).toHaveCount(0);
  await assertNoPageOverflow(page);
  await expect(page).toHaveScreenshot({
    fullPage: true,
    mask: [page.locator(".single-run-summary-grid .studio-metric").filter({ hasText: "运行耗时" }).locator("strong")],
  });
});

test("单次运行失败", async ({ page }) => {
  await page.route(`**/api/run/${visualRunId}`, (route) => json(route, { ...failedRunStatusFixture, logs: failedRunStatusFixture.log_lines }));
  await page.goto(`/#/experiments/${visualRunId}/audit`);
  await expect(page.getByRole("alert")).toContainText("模型训练未完成");
  await expect(page.getByRole("button", { name: "查看实验结果" })).toHaveCount(0);
  await expect(page.locator("details.run-evidence-hub")).not.toHaveAttribute("open", "");
  await assertStablePage(page, /实验运行失败/);
});

test("Agent 多轮运行完成", async ({ page }) => {
  await page.route(`**/api/experiments/${visualRunId}/design-snapshot`, (route) =>
    json(route, {
      ...designSnapshotFixture,
      execution_mode: "agent_optimization",
      agent_session: agentSessionFixture.session,
      agent_match: "exact_run",
    }),
  );
  await page.goto(`/#/experiments/${visualRunId}/audit`);
  await expect(page.getByRole("heading", { level: 1, name: "自动优化运行" })).toBeVisible();
  await expect(page.getByRole("heading", { level: 2, name: /运行完成，已保留本次搜索中的最优候选/ })).toBeVisible();
  await expect(page.locator(".agent-process-step")).toHaveCount(6);
  await expect(page.locator("details.agent-evidence-hub")).not.toHaveAttribute("open", "");
  await expect(page.locator("details.agent-evidence-disclosure")).toHaveCount(3);
  await expect(page.locator("details.agent-evidence-disclosure[open]")).toHaveCount(0);
  await expect(page.getByRole("button", { name: "查看实验结果" })).toHaveCount(1);
  await assertNoPageOverflow(page);
  await expect(page).toHaveScreenshot({ fullPage: true });
});

test("结果", async ({ page }) => {
  await page.getByText("结果", { exact: true }).first().click();
  await expect(page.getByRole("tab")).toHaveCount(4);
  await assertStablePage(page, /视觉回归_超长分类实验名称/);
});

test("结构化 HTML 报告预览", async ({ page }) => {
  await page.getByText("结果", { exact: true }).first().click();
  await page.getByRole("tab", { name: "实验交付" }).click();
  await expect(page.getByText("结构化 HTML 已生成")).toBeVisible();
  await expect(page.getByRole("heading", { name: "模型性能与训练耗时" })).toBeVisible();
  await expect(page.getByRole("link", { name: "下载 HTML 实验报告" })).toBeVisible();
  await expect(page).toHaveScreenshot("structured-report-preview.png", { fullPage: true });
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
});

test("模型评估", async ({ page }) => {
  await openEvaluation(page);
  await expect(page.getByText("加载详细评估", { exact: true })).toHaveCount(0);
  await assertStablePage(page, /视觉回归_超长分类实验名称/);
  await page.getByText("查看 Fold 原始数据", { exact: true }).click();
  const foldTable = page.locator(".fold-raw-table");
  await expect(foldTable).toBeVisible();
  expect(await foldTable.evaluate((node) => node.scrollWidth <= node.clientWidth)).toBe(true);
  await expect(foldTable.locator(".fold-summary-cell").first()).toHaveCSS("text-align", "center");
  const curveCharts = page.locator(".curve-chart");
  await expect(curveCharts).toHaveCount(2);
  const curveGeometry = await curveCharts.evaluateAll((nodes) => nodes.map((node) => {
    const title = node.querySelector(".chart-container-header")!.getBoundingClientRect();
    const description = node.querySelector(".chart-description")!.getBoundingClientRect();
    const plot = node.querySelector(".chart-plot-region")!.getBoundingClientRect();
    return { chartLeft: node.getBoundingClientRect().left, titleTop: title.top, descriptionTop: description.top, descriptionHeight: description.height, plotTop: plot.top, plotHeight: plot.height };
  }));
  if (Math.abs(curveGeometry[0].chartLeft - curveGeometry[1].chartLeft) >= 1) {
    expect(Math.abs(curveGeometry[0].titleTop - curveGeometry[1].titleTop)).toBeLessThan(1);
    expect(Math.abs(curveGeometry[0].descriptionTop - curveGeometry[1].descriptionTop)).toBeLessThan(1);
    expect(Math.abs(curveGeometry[0].plotTop - curveGeometry[1].plotTop)).toBeLessThan(1);
  }
  expect(Math.abs(curveGeometry[0].descriptionHeight - curveGeometry[1].descriptionHeight)).toBeLessThan(1);
  expect(Math.abs(curveGeometry[0].plotHeight - curveGeometry[1].plotHeight)).toBeLessThan(1);
  const legendGap = await page.locator(".learning-curve-chart").evaluate((node) => {
    const xAxisTitle = node.querySelector(".comparison-axis-label")!.getBoundingClientRect();
    const legend = node.querySelector(".diagnostic-legend")!.getBoundingClientRect();
    return legend.top - xAxisTitle.bottom;
  });
  expect(legendGap).toBeGreaterThanOrEqual(20);
  const validationCharts = page.locator(".classification-validation-grid .chart-container");
  await expect(validationCharts).toHaveCount(2);
  const validationGeometry = await validationCharts.evaluateAll((nodes) => nodes.map((node) => {
    const header = node.querySelector(".chart-container-header")!.getBoundingClientRect();
    const plot = node.querySelector(".chart-plot-region")!.getBoundingClientRect();
    return { left: node.getBoundingClientRect().left, headerTop: header.top, plotTop: plot.top, plotHeight: plot.height };
  }));
  if (Math.abs(validationGeometry[0].left - validationGeometry[1].left) >= 1) {
    expect(Math.abs(validationGeometry[0].headerTop - validationGeometry[1].headerTop)).toBeLessThan(1);
    expect(Math.abs(validationGeometry[0].plotTop - validationGeometry[1].plotTop)).toBeLessThan(1);
    const visibleContentTops = await Promise.all([
      page.locator(".confusion-matrix-grid").evaluate((node) => node.getBoundingClientRect().top),
      page.locator(".classification-report-chart .evaluation-table").evaluate((node) => node.getBoundingClientRect().top),
    ]);
    expect(Math.abs(visibleContentTops[0] - visibleContentTops[1])).toBeLessThan(1);
    const reportBounds = await page.locator(".classification-report-chart .evaluation-table").evaluate((node) => {
      const table = node.getBoundingClientRect();
      const validation = node.closest(".classification-validation-grid")!.getBoundingClientRect();
      return { tableRight: table.right, validationRight: validation.right, clientWidth: node.clientWidth, scrollWidth: node.scrollWidth };
    });
    expect(reportBounds.tableRight).toBeLessThanOrEqual(reportBounds.validationRight + 1);
    expect(reportBounds.scrollWidth).toBeLessThanOrEqual(reportBounds.clientWidth);
  }
  await expect(page.locator(".classification-validation-grid .chart-description")).toHaveCount(0);
  expect(Math.abs(validationGeometry[0].plotHeight - validationGeometry[1].plotHeight)).toBeLessThan(1);
  await expect(page.locator(".confusion-y-axis-title")).toHaveCSS("transform", "none");
  const viewportWidth = page.viewportSize()?.width ?? 0;
  if (viewportWidth > 760) expect(await page.locator(".importance-track").first().evaluate((node) => node.getBoundingClientRect().width)).toBeGreaterThanOrEqual(360);
});

test("其他模型仅在展开后加载且缓存结果", async ({ page }) => {
  const requests: string[] = [];
  page.on("request", (request) => {
    if (request.url().includes("/evaluation/gradient_boosting")) requests.push(request.url());
  });
  await openEvaluation(page);
  expect(requests).toHaveLength(0);
  const detail = page.locator("details.model-detail-disclosure").filter({ hasText: "梯度提升分类器" });
  await detail.locator(":scope > summary").click();
  await expect(detail.getByRole("rowheader", { name: "类别_12_长名称验证" }).first()).toBeVisible();
  await assertNoPageOverflow(page);
  expect(requests).toHaveLength(1);
  await detail.locator(":scope > summary").click();
  await detail.locator(":scope > summary").click();
  await page.waitForTimeout(100);
  expect(requests).toHaveLength(1);
});

test("详细评估失败后可以重试", async ({ page }) => {
  await openEvaluation(page);
  const detail = page.locator("details.model-detail-disclosure").filter({ hasText: "逻辑回归分类器" });
  await detail.locator(":scope > summary").click();
  await expect(detail.getByRole("button", { name: "重试" })).toBeVisible();
  await detail.getByRole("button", { name: "重试" }).click();
  await expect(detail.getByRole("heading", { name: "分类报告" })).toBeVisible();
});

test("实验中心", async ({ page }) => {
  await page.getByText("实验中心", { exact: true }).first().click();
  await expect(page.locator(".history-experiment-table tbody tr")).toHaveCount(historyFixture.items.length);
  await assertStablePage(page, /实验中心/);
});

test("实验对比先说明可比性", async ({ page }) => {
  await page.getByText("实验中心", { exact: true }).first().click();
  await page.locator('.history-experiment-table tbody input[type="checkbox"]').nth(0).check();
  await page.locator('.history-experiment-table tbody input[type="checkbox"]').nth(1).check();
  await page.getByRole("button", { name: "比较", exact: true }).click();
  await expect(page.getByRole("heading", { name: "实验对比" })).toBeVisible();
  await expect(page.getByText("不可直接比较", { exact: true }).first()).toBeVisible();
  await expect(page.getByText("B − A 主指标差值")).toBeVisible();
  await expect(page).toHaveScreenshot("experiment-comparison.png", { fullPage: true });
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
});

test("实验中心状态筛选写入 URL 并可刷新恢复", async ({ page }) => {
  await page.getByText("实验中心", { exact: true }).first().click();
  for (const option of [{ label: "运行中", value: "running" }, { label: "已完成", value: "completed" }, { label: "失败", value: "failed" }, { label: "全部", value: "" }]) {
    await page.getByRole("button", { name: option.label, exact: true }).click();
    expect(new URL(page.url()).searchParams.get("status") ?? "").toBe(option.value);
    expect(new URL(page.url()).hash).toBe("#/experiments");
    await expect(page.getByRole("button", { name: option.label, exact: true })).toHaveAttribute("aria-pressed", "true");
  }
  await page.getByRole("button", { name: "失败", exact: true }).click();
  await page.reload();
  await expect(page.getByRole("button", { name: "失败", exact: true })).toHaveAttribute("aria-pressed", "true");
  await page.getByRole("button", { name: "全部", exact: true }).click();
  await page.goBack();
  await expect(page.getByRole("button", { name: "失败", exact: true })).toHaveAttribute("aria-pressed", "true");
  await page.goForward();
  await expect(page.getByRole("button", { name: "全部", exact: true })).toHaveAttribute("aria-pressed", "true");
});

test("统一实验详情四区", async ({ page }) => {
  const pageErrors: string[] = [];
  page.on("pageerror", (error) => pageErrors.push(error.message));
  await page.goto(`/#/experiments/${visualRunId}/overview`);
  await expect(page.getByRole("tab")).toHaveCount(4);
  for (const label of ["实验概览", "实验结果", "实验资产", "运行记录"]) await expect(page.getByRole("tab", { name: label })).toBeVisible();
  await expect(page.locator(".recent-item")).toHaveCount(3);
  const undersized = await page.locator(".experiment-detail-tabs button, .detail-header-actions button").evaluateAll((nodes) => nodes.filter((node) => node.getBoundingClientRect().height < 44).map((node) => node.textContent?.trim()));
  expect(undersized).toEqual([]);
  await page.getByRole("tab", { name: "实验概览" }).focus();
  await expect(page.getByRole("tab", { name: "实验概览" })).toBeFocused();
  await page.getByRole("tab", { name: "实验概览" }).evaluate((element) => (element as HTMLElement).blur());
  expect(pageErrors).toEqual([]);
  await assertStablePage(page, /视觉回归_超长分类实验名称/);
});

test("旧资产深链接恢复到实验资产分区", async ({ page }) => {
  await page.goto(`/#/experiments/${visualRunId}/lineage`);
  await expect(page.getByRole("tab", { name: "实验资产" })).toHaveAttribute("aria-selected", "true");
  await expect(page.getByRole("button", { name: "Lineage 追溯" })).toHaveAttribute("aria-current", "page");
  await assertNoPageOverflow(page);
});

test("设置", async ({ page }) => {
  await page.getByText("设置", { exact: true }).first().click();
  await expect(page.getByText("本地数据占用", { exact: true })).toBeVisible();
  await assertStablePage(page, /工作区设置/);
});

test("核心操作支持键盘焦点和最小触达区域", async ({ page }, testInfo) => {
  test.skip(testInfo.project.name === "mobile-375", "移动端由触控布局截图覆盖");
  await page.getByText("设置", { exact: true }).first().click();
  const actions = page.locator("main button:visible, main summary:visible");
  const count = await actions.count();
  expect(count).toBeGreaterThan(0);
  const undersized = await actions.evaluateAll((nodes) =>
    nodes
      .map((node) => ({
        element: node.tagName.toLowerCase(),
        label: (node.textContent ?? "").trim().replace(/\s+/g, " ").slice(0, 80),
        className: node.getAttribute("class") ?? "",
        height: Math.round(node.getBoundingClientRect().height),
      }))
      .filter(({ height }) => height < 44),
  );
  expect(undersized).toEqual([]);
  await page.locator("body").press("Tab");
  expect(await page.evaluate(() => document.activeElement !== document.body)).toBe(true);
});

test("实验中心在桌面缩放等效宽度下不产生页面溢出", async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== "desktop-1024", "仅在 1024 基准模拟 125% 与 150% 缩放");
  await page.getByText("实验中心", { exact: true }).first().click();
  for (const viewport of [{ width: 819, height: 614 }, { width: 683, height: 512 }]) {
    await page.setViewportSize(viewport);
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
    const resultColumnVisible =
      (await page.getByRole("columnheader", { name: "最佳结果" }).isVisible()) ||
      (await page.locator('[data-label="最佳结果"]:visible').first().isVisible());
    expect(resultColumnVisible).toBe(true);
  }
});

test("模型评估在 1024 宽度的 125% 与 150% 缩放等效视口下不产生页面溢出", async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== "desktop-1024", "仅在 1024 基准模拟 125% 与 150% 缩放");
  await page.goto(`/#/results/${visualRunId}?tab=evaluation`);
  await expect(page.getByRole("heading", { name: "模型排行榜" })).toBeVisible();
  for (const viewport of [{ width: 819, height: 614 }, { width: 683, height: 512 }]) {
    await page.setViewportSize(viewport);
    await expect(page.getByRole("heading", { name: "模型性能对比" })).toBeVisible();
    await expect(page.getByRole("heading", { name: "性能—训练耗时" })).toBeVisible();
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
    expect(await page.locator(".comparison-svg-wrap").first().evaluate((node) => node.scrollWidth >= node.clientWidth)).toBe(true);
  }
});
