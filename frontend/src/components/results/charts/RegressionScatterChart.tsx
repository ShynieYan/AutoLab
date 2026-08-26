import { useMemo, useState } from "react";

import type { RegressionEvaluation } from "../../../types/p0";
import { ChartAxes } from "./ChartAxes";
import { ChartEmptyState } from "./ChartEmptyState";
import { ChartFrame } from "./ChartFrame";
import { ChartTooltip } from "./ChartTooltip";
import {
  DEFAULT_PLOT_BOX,
  formatChartNumber,
  predictionTruthDomains,
  residualDomains,
  scale,
  scatterCoordinates
} from "./chartMath";

export function RegressionScatterChart({ evaluation, mode }: { evaluation: RegressionEvaluation; mode: "prediction" | "residual" }) {
  const [selectedIndex, setSelectedIndex] = useState<number | null>(null);
  const domains = useMemo(() => mode === "prediction" ? predictionTruthDomains(evaluation.points) : residualDomains(evaluation.points), [evaluation.points, mode]);
  const coordinates = useMemo(() => {
    if (!domains) return [];
    return scatterCoordinates(
      evaluation.points,
      domains.x,
      domains.y,
      mode === "prediction" ? (point) => point.true_value : (point) => point.predicted_value,
      mode === "prediction" ? (point) => point.predicted_value : (point) => point.residual
    );
  }, [domains, evaluation.points, mode]);
  const selected = selectedIndex === null ? null : coordinates[selectedIndex] ?? null;
  const lightArtifactWithoutPoints = evaluation.sample_metadata.original_count > 0 && evaluation.sample_metadata.display_count === 0;
  const predictionMode = mode === "prediction";
  const title = predictionMode ? "Prediction vs Truth" : "Residual Plot";
  const description = predictionMode
    ? "横轴为True Value，纵轴为Predicted Value；虚线y=x表示理想预测。"
    : "横轴为Predicted Value，纵轴直接使用后端Residual；Residual = True Value - Predicted Value。";
  const moveSelection = (key: string) => {
    if (!coordinates.length) return;
    const current = selectedIndex ?? 0;
    if (key === "ArrowRight" || key === "ArrowDown") setSelectedIndex(Math.min(coordinates.length - 1, current + 1));
    if (key === "ArrowLeft" || key === "ArrowUp") setSelectedIndex(Math.max(0, current - 1));
  };
  return (
    <ChartFrame title={title} description={description} metadata={<><span><strong>展示点数</strong>{evaluation.sample_metadata.display_count} / {evaluation.sample_metadata.original_count}</span>{evaluation.sample_metadata.sampled ? <span><strong>采样方式</strong>确定性展示采样</span> : null}</>}>
      {!domains || !coordinates.length ? <ChartEmptyState message={lightArtifactWithoutPoints ? "当前非最佳模型仅保存轻量评估，未保存逐点预测数据，因此无法绘制该曲线。" : "未保存可用的回归绘图数据。"} /> : (
        <div className="svg-chart-wrap" onPointerMove={(event) => {
          const element = event.target as Element;
          const indexValue = element.getAttribute("data-point-index");
          if (indexValue !== null) setSelectedIndex(Number(indexValue));
        }}>
          <svg className="evaluation-svg-chart scatter-chart" viewBox="0 0 440 310" role="img" tabIndex={0} aria-label={`${title}，展示${coordinates.length}个后端采样点`} onFocus={() => setSelectedIndex((value) => value ?? 0)} onKeyDown={(event) => { if (event.key.startsWith("Arrow")) { event.preventDefault(); moveSelection(event.key); } }}>
            <title>{title}</title><desc>{description}。使用方向键逐点检查，sample position不是业务行ID。</desc>
            <ChartAxes box={DEFAULT_PLOT_BOX} xDomain={domains.x} yDomain={domains.y} xLabel={predictionMode ? "True Value" : "Predicted Value"} yLabel={predictionMode ? "Predicted Value" : "Residual"} />
            {predictionMode ? <line className="chart-reference-line" x1={scale(domains.x.min, domains.x, DEFAULT_PLOT_BOX.left, DEFAULT_PLOT_BOX.left + DEFAULT_PLOT_BOX.width)} y1={scale(domains.x.min, domains.y, DEFAULT_PLOT_BOX.top + DEFAULT_PLOT_BOX.height, DEFAULT_PLOT_BOX.top)} x2={scale(domains.x.max, domains.x, DEFAULT_PLOT_BOX.left, DEFAULT_PLOT_BOX.left + DEFAULT_PLOT_BOX.width)} y2={scale(domains.x.max, domains.y, DEFAULT_PLOT_BOX.top + DEFAULT_PLOT_BOX.height, DEFAULT_PLOT_BOX.top)} /> : <line className="chart-reference-line zero" x1={DEFAULT_PLOT_BOX.left} x2={DEFAULT_PLOT_BOX.left + DEFAULT_PLOT_BOX.width} y1={scale(0, domains.y, DEFAULT_PLOT_BOX.top + DEFAULT_PLOT_BOX.height, DEFAULT_PLOT_BOX.top)} y2={scale(0, domains.y, DEFAULT_PLOT_BOX.top + DEFAULT_PLOT_BOX.height, DEFAULT_PLOT_BOX.top)} />}
            <g className="scatter-points">{coordinates.map((coordinate, index) => <circle key={index} data-point-index={index} className={selectedIndex === index ? "selected" : ""} cx={coordinate.x} cy={coordinate.y} r={selectedIndex === index ? 4 : 2.35} />)}</g>
          </svg>
          {selected ? <ChartTooltip xPercent={selected.x / 440 * 100} yPercent={selected.y / 310 * 100} lines={[{ label: "Sample position", value: String(selected.point.sample_position) }, { label: "True", value: formatChartNumber(selected.point.true_value) }, { label: "Predicted", value: formatChartNumber(selected.point.predicted_value) }, ...(predictionMode ? [] : [{ label: "Residual", value: formatChartNumber(selected.point.residual) }])]} /> : null}
          {selected ? <p className="chart-keyboard-summary">Sample position {selected.point.sample_position}（Artifact位置，不是业务行ID） · True {formatChartNumber(selected.point.true_value)} · Predicted {formatChartNumber(selected.point.predicted_value)}{predictionMode ? "" : ` · Residual ${formatChartNumber(selected.point.residual)}`}</p> : <p className="chart-keyboard-summary">聚焦图表后，可用方向键逐点检查。</p>}
        </div>
      )}
    </ChartFrame>
  );
}
