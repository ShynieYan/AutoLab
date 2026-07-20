import type { ReactNode } from "react";

type StatusBadgeProps = {
  tone?: "neutral" | "success" | "warning" | "danger";
  children: ReactNode;
};

export function StatusBadge({ tone = "neutral", children }: StatusBadgeProps) {
  return <span className={`status-badge ${tone}`}>{children}</span>;
}
