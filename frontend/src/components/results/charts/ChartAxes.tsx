import type { NumericDomain, PlotBox } from "./chartMath";
import { axisTicks, formatChartNumber, scale } from "./chartMath";

export function ChartAxes({ box, xDomain, yDomain, xLabel, yLabel }: { box: PlotBox; xDomain: NumericDomain; yDomain: NumericDomain; xLabel: string; yLabel: string }) {
  const xTicks = axisTicks(xDomain);
  const yTicks = axisTicks(yDomain);
  return (
    <g className="chart-axes" aria-hidden="true">
      {xTicks.map((tick) => { const x = scale(tick, xDomain, box.left, box.left + box.width); return <g key={`x-${tick}`}><line x1={x} x2={x} y1={box.top} y2={box.top + box.height} /><text x={x} y={box.top + box.height + 18} textAnchor="middle">{formatChartNumber(tick)}</text></g>; })}
      {yTicks.map((tick) => { const y = scale(tick, yDomain, box.top + box.height, box.top); return <g key={`y-${tick}`}><line x1={box.left} x2={box.left + box.width} y1={y} y2={y} /><text x={box.left - 9} y={y + 4} textAnchor="end">{formatChartNumber(tick)}</text></g>; })}
      <line className="chart-axis-line" x1={box.left} x2={box.left + box.width} y1={box.top + box.height} y2={box.top + box.height} />
      <line className="chart-axis-line" x1={box.left} x2={box.left} y1={box.top} y2={box.top + box.height} />
      <text className="chart-axis-label" x={box.left + box.width / 2} y={box.top + box.height + 42} textAnchor="middle">{xLabel}</text>
      <text className="chart-axis-label" transform={`translate(16 ${box.top + box.height / 2}) rotate(-90)`} textAnchor="middle">{yLabel}</text>
    </g>
  );
}
