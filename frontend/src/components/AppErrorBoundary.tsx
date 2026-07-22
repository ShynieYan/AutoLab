import { Component, type ErrorInfo, type ReactNode } from "react";

type Props = { children: ReactNode };
type State = { failed: boolean };

export class AppErrorBoundary extends Component<Props, State> {
  state: State = { failed: false };

  static getDerivedStateFromError(): State {
    return { failed: true };
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    console.error("AutoLab page rendering failed", error, info.componentStack);
  }

  private recover = () => {
    try {
      globalThis.localStorage?.removeItem("autolab.setup-v2.session");
      globalThis.localStorage?.removeItem("autolab.agent.session_id");
    } catch {
      // Reloading still helps when browser storage is unavailable.
    }
    globalThis.location.replace(`${globalThis.location.pathname}?recovered=${Date.now()}`);
  };

  render() {
    if (!this.state.failed) return this.props.children;
    return (
      <main className="startup-recovery" role="alert">
        <section className="studio-panel startup-recovery-card">
          <span className="studio-kicker">AutoLab 页面恢复</span>
          <h1>页面状态加载失败</h1>
          <p>浏览器中保存的旧实验状态可能与当前版本不兼容。清除本地草稿后即可返回首页，不会删除后端实验记录。</p>
          <button className="primary-button" type="button" onClick={this.recover}>清除旧页面状态并返回首页</button>
        </section>
      </main>
    );
  }
}
