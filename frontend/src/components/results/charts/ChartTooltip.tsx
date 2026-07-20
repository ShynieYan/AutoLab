export type ChartTooltipLine = { label: string; value: string };

export function ChartTooltip({ xPercent, yPercent, lines }: { xPercent: number; yPercent: number; lines: ChartTooltipLine[] }) {
  const left = Math.min(82, Math.max(18, xPercent));
  const top = Math.min(78, Math.max(16, yPercent));
  return (
    <div className="chart-tooltip" style={{ left: `${left}%`, top: `${top}%` }} role="status">
      {lines.map((line) => <span key={line.label}><strong>{line.label}</strong>{line.value}</span>)}
    </div>
  );
}
