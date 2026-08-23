const modelLabels: Record<string, string> = {
  rf: "随机森林",
  logistic_regression: "逻辑回归分类器",
  random_forest: "随机森林分类器",
  gradient_boosting: "梯度提升树",
  decision_tree: "决策树",
  decision_tree_classifier: "决策树分类器",
  decision_tree_regressor: "决策树回归器",
  linear_regression: "线性回归",
  ridge: "岭回归",
  lasso: "Lasso 回归",
  elastic_net: "弹性网络",
  xgboost: "XGBoost",
  xgboost_classifier: "XGBoost分类器",
  xgboost_regressor: "XGBoost回归器",
  lightgbm: "LightGBM",
  catboost: "CatBoost",
  svm: "支持向量机分类器",
  knn: "K 近邻",
  knn_classifier: "K近邻分类器",
  knn_regressor: "K近邻回归器",
  gaussian_nb: "高斯朴素贝叶斯分类器",
  gradient_boosting_classifier: "梯度提升分类器",
  gradient_boosting_regressor: "梯度提升回归器",
  random_forest_regressor: "随机森林回归器",
  svr: "支持向量回归器"
};

const metricLabels: Record<string, string> = {
  accuracy: "准确率",
  precision: "精确率",
  recall: "召回率",
  f1: "F1",
  macro_precision: "宏平均精确率",
  macro_recall: "宏平均召回率",
  macro_f1: "宏平均 F1",
  weighted_f1: "加权 F1",
  roc_auc: "ROC-AUC",
  pr_auc: "PR-AUC",
  mae: "平均绝对误差",
  mse: "均方误差",
  rmse: "均方根误差",
  r2: "决定系数 R²"
};

const taskLabels: Record<string, string> = {
  classification: "分类",
  binary_classification: "二分类",
  multiclass_classification: "多分类",
  regression: "回归"
};

const validationLabels: Record<string, string> = {
  k_fold: "K 折交叉验证",
  stratified_k_fold: "分层 K 折交叉验证",
  group_k_fold: "分组 K 折交叉验证",
  leave_one_group_out: "留一组交叉验证 / Leave-One-Group-Out",
  train_test_split: "训练集/测试集划分"
};

const budgetLabels: Record<string, string> = { quick: "快速", standard: "标准", deep: "深度" };
const statusLabels: Record<string, string> = {
  draft: "草案",
  queued: "等待运行",
  running: "运行中",
  completed: "已完成",
  failed: "失败",
  cancelled: "已取消",
  paused: "已暂停",
  stable: "稳定"
};
const stageLabels: Record<string, string> = {
  starting_run: "正在启动实验",
  queued: "等待运行",
  compiling: "正在进行执行前检查",
  training: "正在训练模型",
  evaluating: "正在评估模型",
  completed: "实验已完成",
  failed: "实验执行失败"
};
const sourceLabels: Record<string, string> = {
  user: "用户设置",
  planner: "AI推荐",
  default: "系统默认",
  rule_based: "规则分析",
  "Confirmed Plan": "已确认方案",
  "Experiment History": "实验历史",
  "Experiment History Rule": "实验历史规则",
  "Evaluation Rule": "评估规则",
  "Run Service": "运行服务"
};
const levelLabels: Record<string, string> = { low: "低", medium: "中", high: "高", unknown: "暂无信息" };
const controlModeLabels: Record<string, string> = {
  ai_auto: "AutoLab 自动设计",
  hybrid: "AutoLab 辅助设计",
  expert: "专家配置"
};

function normalized(value?: string | null) { return value?.trim() ?? ""; }
function safeLabel(map: Record<string, string>, value?: string | null, fallback = "暂无信息") {
  const key = normalized(value);
  return key ? map[key] ?? fallback : fallback;
}

export function modelLabel(value?: string | null, displayNames?: Record<string, string>, fallback?: string) {
  const key = normalized(value);
  if (!key) return fallback || "模型信息暂不可用";
  return displayNames?.[key] || modelLabels[key] || fallback || readableTechnicalName(key);
}
function readableTechnicalName(value: string) {
  return value.split(/[_-]+/).filter(Boolean).map((part) => part.toUpperCase() === "NB" ? "NB" : part.charAt(0).toUpperCase() + part.slice(1)).join(" ");
}
export function metricLabel(value?: string | null) { return safeLabel(metricLabels, value, "未知指标"); }
export function taskTypeLabel(value?: string | null) { return safeLabel(taskLabels, value, "未知任务类型"); }
export function validationLabel(value?: string | null) { return safeLabel(validationLabels, value, "未知验证策略"); }
export function searchBudgetLabel(value?: string | null) { return safeLabel(budgetLabels, value, "未设置搜索预算"); }
export function runStatusLabel(value?: string | null) { return safeLabel(statusLabels, normalized(value).toLowerCase(), "未知状态"); }
export function runStageLabel(value?: string | null) { return safeLabel(stageLabels, normalized(value).toLowerCase(), "阶段信息暂不可用"); }
export function provenanceSourceLabel(value?: string | null) { return safeLabel(sourceLabels, value, "其他来源"); }
export function capabilityLevelLabel(value?: string | null) { return safeLabel(levelLabels, normalized(value).toLowerCase()); }
export function controlModeLabel(value?: string | null, fallback = "历史模式未记录") { return safeLabel(controlModeLabels, normalized(value).toLowerCase(), fallback); }
