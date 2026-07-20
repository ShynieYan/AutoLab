type StatusSummaryCardProps = {
  title: string;
  items: Array<{ label: string; value: string | number }>;
};

export function StatusSummaryCard({ title, items }: StatusSummaryCardProps) {
  return (
    <aside className="status-summary-card">
      <h2>{title}</h2>
      <div className="summary-list">
        {items.map((item) => (
          <div key={item.label}>
            <span>{item.label}</span>
            <strong>{item.value}</strong>
          </div>
        ))}
      </div>
    </aside>
  );
}

