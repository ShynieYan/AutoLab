import type { CSSProperties, ReactNode } from "react";

import { chartTheme } from "./chartTheme";

const chartThemeStyle = {
  "--chart-font-title": `${chartTheme.typography.title}px`,
  "--chart-font-axis-title": `${chartTheme.typography.axisTitle}px`,
  "--chart-font-axis-label": `${chartTheme.typography.axisLabel}px`,
  "--chart-font-legend": `${chartTheme.typography.legend}px`,
  "--chart-font-tooltip": `${chartTheme.typography.tooltip}px`,
  "--chart-font-annotation": `${chartTheme.typography.annotation}px`,
  "--chart-color-primary": chartTheme.colors.primary,
  "--chart-color-secondary": chartTheme.colors.secondary,
  "--chart-color-text": chartTheme.colors.text,
  "--chart-color-muted": chartTheme.colors.muted,
  "--chart-color-grid": chartTheme.colors.grid,
  "--chart-color-axis": chartTheme.colors.axis,
  "--chart-color-reference": chartTheme.colors.reference,
  "--chart-description-height": `${chartTheme.layout.descriptionHeight}px`,
  "--chart-plot-height": `${chartTheme.layout.plotHeight}px`,
  "--chart-footer-height": `${chartTheme.layout.footerHeight}px`,
  "--chart-matrix-header-height": `${chartTheme.layout.matrixHeaderHeight}px`,
} as CSSProperties;

export function ChartFrame({
  title,
  description,
  metadata,
  children,
  footer,
  className = "",
  wide = false
}: {
  title: string;
  description: string;
  metadata?: ReactNode;
  children: ReactNode;
  footer?: ReactNode;
  className?: string;
  wide?: boolean;
}) {
  return (
    <figure className={`evaluation-chart chart-container ${description ? "has-description" : "without-description"} ${wide ? "wide" : ""} ${className}`.trim()} style={chartThemeStyle}>
      <figcaption className="chart-container-header">
        <div className="chart-title-row"><h6>{title}</h6></div>
        {metadata ? <div className="chart-metadata">{metadata}</div> : null}
      </figcaption>
      {description ? <p className="chart-description">{description}</p> : null}
      <div className="chart-plot-region">{children}</div>
      <div className="chart-footer">{footer}</div>
    </figure>
  );
}
