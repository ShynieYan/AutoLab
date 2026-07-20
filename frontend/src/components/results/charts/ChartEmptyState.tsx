import { ChartNoAxesCombined } from "lucide-react";

export function ChartEmptyState({ message }: { message: string }) {
  return <div className="chart-empty-state" role="status"><ChartNoAxesCombined size={18} aria-hidden="true" /><span>{message}</span></div>;
}
