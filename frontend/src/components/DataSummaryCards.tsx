import type { DatasetSummary } from "../types/p0";

type DataSummaryCardsProps = {
  dataset: DatasetSummary;
  targetColumn?: string;
  groupColumn?: string;
};

export function DataSummaryCards({ dataset, targetColumn, groupColumn }: DataSummaryCardsProps) {
  const items = [
    { label: "文件名", value: dataset.filename },
    { label: "样本数", value: dataset.rows },
    { label: "列数", value: dataset.columns },
    { label: "疑似 Target", value: targetColumn || dataset.target_candidates[0] || "-" },
    { label: "疑似 Group", value: groupColumn || dataset.group_candidates[0] || "-" }
  ];

  return (
    <div className="data-summary-grid">
      {items.map((item) => (
        <div key={item.label} className="data-summary-card">
          <span>{item.label}</span>
          <strong>{item.value}</strong>
        </div>
      ))}
    </div>
  );
}

