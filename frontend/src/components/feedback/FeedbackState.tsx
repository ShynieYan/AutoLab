import type { ReactNode } from "react";
import { AlertTriangle, CheckCircle2, CircleAlert, Info, LoaderCircle } from "lucide-react";

type Tone = "info" | "success" | "warning" | "danger" | "loading";

const icons = { info: Info, success: CheckCircle2, warning: AlertTriangle, danger: CircleAlert, loading: LoaderCircle };

export function FeedbackState({ tone = "info", title, description, action, compact = false, className = "" }: {
  tone?: Tone;
  title: string;
  description?: string;
  action?: ReactNode;
  compact?: boolean;
  className?: string;
}) {
  const Icon = icons[tone];
  return <section className={`feedback-state studio-alert ${tone === "loading" ? "info" : tone} ${compact ? "compact" : ""} ${className}`} role={tone === "danger" ? "alert" : "status"} aria-live={tone === "danger" ? "assertive" : "polite"}>
    <Icon size={compact ? 17 : 20} className={tone === "loading" ? "feedback-state-spinner" : ""} aria-hidden="true" />
    <div className="feedback-state-content"><strong>{title}</strong>{description ? <p>{description}</p> : null}</div>
    {action ? <div className="feedback-state-action">{action}</div> : null}
  </section>;
}
