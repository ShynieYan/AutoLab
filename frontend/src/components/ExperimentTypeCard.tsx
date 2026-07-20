import type { ReactNode } from "react";
import { ArrowRight } from "lucide-react";

type ExperimentTypeCardProps = {
  title: string;
  subtitle: string;
  description: string;
  tags: string[];
  icon: ReactNode;
  highlighted?: boolean;
  disabledTone?: boolean;
  actionLabel: string;
  onClick: () => void;
};

export function ExperimentTypeCard({
  title,
  subtitle,
  description,
  tags,
  icon,
  highlighted = false,
  disabledTone = false,
  actionLabel,
  onClick
}: ExperimentTypeCardProps) {
  return (
    <button
      className={`experiment-type-card ${highlighted ? "highlighted" : ""} ${disabledTone ? "muted" : ""}`}
      type="button"
      onClick={onClick}
    >
      <div className="experiment-card-top">
        <div className="experiment-card-icon">{icon}</div>
        <div className="tag-row">
          {tags.map((tag) => (
            <span key={tag} className={highlighted ? "soft-tag blue" : "soft-tag"}>
              {tag}
            </span>
          ))}
        </div>
      </div>
      <div>
        <h2>{title}</h2>
        <h3>{subtitle}</h3>
        <p>{description}</p>
      </div>
      <span className="card-action">
        {actionLabel}
        <ArrowRight size={16} />
      </span>
    </button>
  );
}

