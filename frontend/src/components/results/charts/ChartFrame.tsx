import type { ReactNode } from "react";

export function ChartFrame({
  title,
  description,
  metadata,
  children,
  wide = false
}: {
  title: string;
  description: string;
  metadata?: ReactNode;
  children: ReactNode;
  wide?: boolean;
}) {
  return (
    <figure className={`evaluation-chart ${wide ? "wide" : ""}`}>
      <figcaption>
        <div><h6>{title}</h6><p>{description}</p></div>
        {metadata ? <div className="chart-metadata">{metadata}</div> : null}
      </figcaption>
      {children}
    </figure>
  );
}
