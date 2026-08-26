export const chartTheme = {
  typography: {
    title: 16,
    axisTitle: 14,
    axisLabel: 13,
    legend: 13,
    tooltip: 13,
    annotation: 13,
  },
  colors: {
    primary: "#159184",
    secondary: "#365f7a",
    text: "#334155",
    muted: "#64748b",
    grid: "#dce7ec",
    axis: "#8da1ae",
    reference: "#7b8a9a",
    categorical: ["#159184", "#365f7a", "#b06b34", "#765c9e", "#3f7f5f", "#b04f68", "#5977a8", "#8a6f38"],
  },
  layout: {
    descriptionHeight: 48,
    plotHeight: 350,
    footerHeight: 28,
    legendAxisGap: 24,
    matrixHeaderHeight: 56,
  },
} as const;

export type ChartTheme = typeof chartTheme;
