import type { ReactNode } from "react";

type FormSectionCardProps = {
  title: string;
  description?: string;
  right?: ReactNode;
  children: ReactNode;
  collapsed?: boolean;
  onToggle?: () => void;
};

export function FormSectionCard({ title, description, right, children, collapsed, onToggle }: FormSectionCardProps) {
  return (
    <section className="form-section-card">
      <div className="section-card-header">
        <div>
          <h2>{title}</h2>
          {description ? <p>{description}</p> : null}
        </div>
        {onToggle ? (
          <button className="ghost-button" type="button" onClick={onToggle}>
            {collapsed ? "展开" : "收起"}
          </button>
        ) : (
          right
        )}
      </div>
      {!collapsed ? children : null}
    </section>
  );
}

