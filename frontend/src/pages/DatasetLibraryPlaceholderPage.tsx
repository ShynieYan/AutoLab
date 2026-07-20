import { ArrowLeft, FolderOpen } from "lucide-react";

import type { PageKey } from "../app/App";
import { PageHeader } from "../components/PageHeader";

type Props = {
  navigate: (page: PageKey) => void;
};

export function DatasetLibraryPlaceholderPage({ navigate }: Props) {
  return (
    <section className="page-stack">
      <PageHeader title="数据集" description="该入口尚未开放，请从新建实验上传数据。" />

      <section className="placeholder-card">
        <div className="placeholder-icon">
          <FolderOpen size={28} />
        </div>
        <div>
          <h2>数据集仓库暂未开放</h2>
          <p>后续版本支持数据集管理。当前 P0.5 请从首页的 Feature Table AutoML 卡片开始新实验。</p>
        </div>
      </section>

      <button className="secondary-button" type="button" onClick={() => navigate("home")}>
        <ArrowLeft size={16} />
        返回首页
      </button>
    </section>
  );
}
