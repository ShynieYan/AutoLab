import { Component, type ErrorInfo, type ReactNode } from "react";

export class ChartErrorBoundary extends Component<{ children: ReactNode; resetKey: string }, { failed: boolean }> {
  state = { failed: false };

  static getDerivedStateFromError() {
    return { failed: true };
  }

  componentDidCatch(_error: Error, _info: ErrorInfo) {
    // Chart failure is intentionally isolated from scalar metrics and model details.
  }

  componentDidUpdate(previous: Readonly<{ children: ReactNode; resetKey: string }>) {
    if (previous.resetKey !== this.props.resetKey && this.state.failed) this.setState({ failed: false });
  }

  render() {
    if (this.state.failed) return <div className="chart-empty-state" role="status">图表渲染失败，数字指标和模型详情仍可查看。</div>;
    return this.props.children;
  }
}
