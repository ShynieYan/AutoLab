import { useEffect, useMemo, useState } from "react";
import { getLLMSettings, getModelCapabilities } from "../../api/client";
import type { DatasetSummary, LLMSettings } from "../../types/p0";
import type {
  AgentOptimizationDraft,
  AIReview,
  ControlMode,
  DecisionField,
  ExecutionMode,
  FieldDecision,
  ModelCapability,
} from "../../types/setupV2";
import { FeedbackState } from "../feedback/FeedbackState";
import { capabilityLevelLabel, metricLabel } from "../presentation/displayLabels";

const NONE = "__none__";
type DetailedTaskType = "binary_classification" | "multiclass_classification" | "regression";

const metricOptionsByTask: Record<DetailedTaskType, AIReview["configuration_options"]["metrics"]> = {
  binary_classification: [
    { value: "f1", label: "F1", description: "综合评价查准率与查全率，适合二分类任务。" },
    { value: "macro_f1", label: "Macro F1", description: "平等评价两个类别，适合类别不均衡数据。" },
    { value: "accuracy", label: "Accuracy", description: "评价总体预测正确率，适合类别相对均衡的数据。" },
  ],
  multiclass_classification: [
    { value: "macro_f1", label: "Macro F1", description: "平等评价每个类别，适合多分类任务。" },
    { value: "accuracy", label: "Accuracy", description: "评价总体预测正确率，适合类别相对均衡的数据。" },
  ],
  regression: [
    { value: "rmse", label: "RMSE", description: "对较大预测误差更敏感。" },
    { value: "mae", label: "MAE", description: "直接反映平均绝对预测误差。" },
    { value: "r2", label: "R²", description: "评价模型对目标变量波动的解释程度。" },
  ],
};

type Props = {
  dataset: DatasetSummary;
  review: AIReview;
  controlMode: ControlMode;
  decisions: Partial<Record<DecisionField, FieldDecision>>;
  experimentName: string;
  error: string | null;
  loading: boolean;
  onControlMode: (mode: ControlMode) => void;
  onDecision: (field: DecisionField, value: unknown, reason: string) => void;
  executionMode: ExecutionMode;
  agentDraft: AgentOptimizationDraft;
  onExecutionMode: (value: ExecutionMode) => void;
  onAgentDraft: (value: AgentOptimizationDraft) => void;
  onExperimentName: (value: string) => void;
  onGenerate: () => void;
  readOnly?: boolean;
};

export function ExperimentSettingsPanel(props: Props) {
  const {
    dataset,
    review,
    decisions,
    experimentName,
    error,
    loading,
    executionMode,
    agentDraft,
    onDecision,
    onExecutionMode,
    onAgentDraft,
    onExperimentName,
    onGenerate,
    readOnly = false,
  } = props;
  const [models, setModels] = useState<ModelCapability[]>([]);
  const [modelError, setModelError] = useState<string | null>(null);
  const [featureQuery, setFeatureQuery] = useState("");
  const [featureType, setFeatureType] = useState("all");
  const [modelQuery, setModelQuery] = useState("");
  const [modelType, setModelType] = useState("all");
  const [modelMode, setModelMode] = useState<"auto" | "all" | "manual">(
    decisions.models ? "manual" : "auto",
  );
  const [advancedOpen, setAdvancedOpen] = useState(false);
  const [agentMode, setAgentMode] = useState<LLMSettings["agent_mode_effective"]>("rule_based");
  const selectedTarget = String(decisions.target?.value ?? review.dataset_facts.target_column ?? "");
  const targetColumn = dataset.column_summaries.find((column) => column.name === selectedTarget);
  const inferredTask = inferDetailedTask(dataset.rows, targetColumn?.dtype, targetColumn?.unique_count);
  const effectiveTask = (decisions.task_type?.value as DetailedTaskType | undefined) ?? inferredTask;

  useEffect(() => {
    let active = true;
    void getModelCapabilities(
      effectiveTask === "regression"
        ? "regression"
        : "classification",
    )
      .then((value) => {
        if (active) {
          setModels(value);
          setModelError(null);
        }
      })
      .catch(() => {
        if (active) setModelError("模型能力目录暂时不可用，请稍后重试。");
      });
    return () => {
      active = false;
    };
  }, [effectiveTask]);

  useEffect(() => {
    void getLLMSettings().then((value) => setAgentMode(value.agent_mode_effective)).catch(() => setAgentMode("rule_based"));
  }, []);

  useEffect(() => {
    if (error?.includes("高级设置")) setAdvancedOpen(true);
  }, [error]);

  const targetQuestion = review.questions.find(
    (item) => item.question_code === "CONFIRM_TARGET",
  );
  const groupQuestion = review.questions.find(
    (item) => item.question_code === "CONFIRM_GROUP",
  );
  const positiveClassOptions = [...new Set(dataset.preview
    .map((row) => row[selectedTarget])
    .filter((value) => value !== null && value !== undefined)
    .map(String))];
  const usesGroup = decisions.group?.value !== null && decisions.group?.value !== undefined;
  const selectedGroupCount = usesGroup
    ? dataset.column_summaries.find((column) => column.name === String(decisions.group?.value))?.unique_count ?? 0
    : 0;
  const targetClassCounts = positiveClassOptions.map((label) => dataset.preview.filter((row) => String(row[selectedTarget]) === label).length);
  const minimumClassCount = Math.min(...targetClassCounts);
  const taskValidationOptions: AIReview["configuration_options"]["validations"] = [
    {
      value: effectiveTask === "regression" ? "k_fold" : "stratified_k_fold",
      label: effectiveTask === "regression" ? "五折交叉验证" : "分层五折交叉验证",
      description: effectiveTask === "regression" ? "将样本划分为五折，适合回归任务。" : "保持各折类别比例，适合分类任务。",
    },
    { value: "group_k_fold", label: "分组五折交叉验证", description: "按主体字段划分五折，至少需要 5 个不同分组。" },
    { value: "leave_one_group_out", label: "留一组验证", description: "每次留出一个完整分组进行验证。" },
  ];
  const validationOptions = taskValidationOptions.filter((option) =>
    usesGroup
      ? option.value === "group_k_fold" || option.value === "leave_one_group_out"
      : option.value === "stratified_k_fold" || option.value === "k_fold",
  ).map((option) => option.value === "stratified_k_fold" && Number.isFinite(minimumClassCount) && minimumClassCount < 5
    ? { ...option, available: false, unavailable_reason: `最少类别只有 ${minimumClassCount} 条样本，分层五折要求每类至少 5 条。` }
    : option.value === "group_k_fold" && selectedGroupCount < 5
    ? { ...option, available: false, unavailable_reason: `当前只有 ${selectedGroupCount} 个 Group，分组五折至少需要 5 个。` }
    : option.value === "leave_one_group_out" && selectedGroupCount < 2
      ? { ...option, available: false, unavailable_reason: "留一组验证至少需要 2 个 Group。" }
      : option);
  const configurable = true;
  const expert = false;
  const selectedModels = Array.isArray(decisions.models?.value)
    ? (decisions.models!.value as string[])
    : [];
  const selectedFeatures = Array.isArray(decisions.features?.value)
    ? (decisions.features!.value as string[])
    : [];
  const featureMode = !decisions.features
    ? "auto"
    : selectedFeatures.length
      ? "manual"
      : "all";
  const excluded = new Set([
    String(decisions.target?.value ?? ""),
    String(decisions.group?.value ?? ""),
  ]);
  const availableFeatures = dataset.column_summaries.filter(
    (column) => !excluded.has(column.name),
  );
  const filteredFeatures = useMemo(
    () =>
      availableFeatures.filter(
        (column) =>
          column.name.toLowerCase().includes(featureQuery.toLowerCase()) &&
          (featureType === "all" || column.dtype === featureType),
      ),
    [availableFeatures, featureQuery, featureType],
  );
  const featureTypes = [
    ...new Set(availableFeatures.map((item) => item.dtype)),
  ];
  const resources = (decisions.resource_constraints?.value || {}) as Record<
    string,
    unknown
  >;
  const modelOptions = models.length
    ? models
    : review.configuration_options.models.map((item) => ({
        model_id: item.value,
        display_name_cn: item.label,
        task_type: effectiveTask === "regression" ? "regression" : "classification",
        available: item.available !== false,
        dependency_status: item.available === false ? "missing" : "available",
        dependency_requirement: null,
        supports_probability: false,
        supports_decision_function: false,
        supports_feature_importance: false,
        memory_level: "unknown",
        training_cost_level: "unknown",
        deployment_size_estimate: "unknown",
        recommended_dataset_size: "unknown",
        excluded_reason: item.unavailable_reason ?? null,
      }));
  const availableModelIds = modelOptions
    .filter((model) => model.available)
    .map((model) => model.model_id);
  const filteredModels = modelOptions.filter((model) =>
    `${model.display_name_cn} ${model.model_id}`.toLowerCase().includes(modelQuery.toLowerCase()) &&
    (modelType === "all" || model.training_cost_level === modelType),
  );

  const updateResources = (update: Record<string, unknown>) => {
    onDecision(
      "resource_constraints",
      { ...resources, ...update },
      "用户明确设置模型部署约束。",
    );
  };
  const optionalDecision = (
    field: DecisionField,
    value: string,
    reason: string,
  ) => onDecision(field, value === NONE ? undefined : value, reason);
  const setFeatureValues = (values: string[]) =>
    onDecision(
      "features",
      values,
      `用户手动选择 ${values.length} 个特征参与实验。`,
    );

  return (
    <fieldset className="setup-readonly-fieldset" disabled={readOnly} aria-disabled={readOnly}>
    <div className="setup-v2-stack">
      <nav className="setup-config-index" aria-label="实验设置目录">
        {[
          ["1", "数据定义", "选择目标字段、分组字段和特征范围。"],
          ["2", "模型与验证", "确认评价指标、验证策略和候选模型。"],
          ["3", "Agent 目标与预算", "设置优化目标、搜索强度和预算。"],
          ["4", "高级设置", "查看授权范围、专家调试和资源约束。"],
        ].map(([index, title, description]) => (
          <div key={index}>
            <span>{index}</span>
            <p><strong>{title}</strong><small>{description}</small></p>
          </div>
        ))}
      </nav>
      <section className="studio-panel semantic-panel">
        <div className="studio-section-heading">
          <div>
            <span className="studio-kicker">1 · 数据定义</span>
            <h2>目标、分组与特征</h2>
            <p>确认实验数据语义；未手动设置的字段由系统推荐。</p>
          </div>
        </div>
        <div className="semantic-grid">
          <label>
            目标变量 *
            <select
              value={String(decisions.target?.value ?? "")}
              onChange={(event) =>
                onDecision(
                  "target",
                  event.target.value,
                  "目标变量已由用户根据实验目的确认。",
                )
              }
            >
              <option value="">请选择目标变量</option>
              {targetQuestion?.options.map((option) => (
                <option key={String(option.value)} value={String(option.value)}>
                  {option.label}
                </option>
              ))}
            </select>
            <small>{targetQuestion?.question}</small>
          </label>
          {groupQuestion ? (
            <fieldset className="group-confirmation">
              <legend>分组验证依据 *</legend>
              <p>
                检测到疑似主体标识字段，是否用于避免同一主体跨训练集与验证集？
              </p>
              {groupQuestion.options.map((option) => {
                const encoded =
                  option.value === null ? NONE : String(option.value);
                const selected =
                  decisions.group &&
                  (decisions.group.value === null
                    ? NONE
                    : String(decisions.group.value)) === encoded;
                return (
                  <label key={encoded}>
                    <input
                      type="radio"
                      name="group-decision"
                      checked={Boolean(selected)}
                      onChange={() =>
                        onDecision(
                          "group",
                          option.value,
                          option.value === null
                            ? "用户确认不使用分组字段。"
                            : "用户确认该字段代表独立主体，用于分组验证。",
                        )
                      }
                    />
                    <span>{option.label}</span>
                  </label>
                );
              })}
            </fieldset>
          ) : (
            <label className="settings-form-field">
              分组字段（可选）
              <select
                aria-label="可选分组字段"
                value={decisions.group?.value == null ? NONE : String(decisions.group.value)}
                onChange={(event) => onDecision(
                  "group",
                  event.target.value === NONE ? null : event.target.value,
                  event.target.value === NONE ? "用户确认不使用分组字段。" : "用户手动选择分组字段，用于分组验证。",
                )}
              >
                <option value={NONE}>不使用分组字段</option>
                {dataset.column_summaries.filter((column) => column.name !== String(decisions.target?.value ?? "")).map((column) => (
                  <option key={column.name} value={column.name}>{column.name}</option>
                ))}
              </select>
              <small>系统未检测到疑似分组字段；仍可手动选择，选择后该字段将从特征候选中排除。</small>
            </label>
          )}
          <label className="settings-form-field">
            任务类型
            <select
              value={String(decisions.task_type?.value ?? NONE)}
              onChange={(event) => optionalDecision(
                "task_type",
                event.target.value,
                "用户根据目标变量语义明确指定任务类型。",
              )}
            >
              <option value={NONE}>自动识别（当前：{taskTypeLabel(inferredTask)}）</option>
              <option value="binary_classification" disabled={targetColumn?.unique_count !== 2}>二分类</option>
              <option value="multiclass_classification" disabled={!canUseMulticlass(dataset.rows, targetColumn?.dtype, targetColumn?.unique_count)}>多分类</option>
              <option value="regression" disabled={!isNumericType(targetColumn?.dtype)}>回归</option>
            </select>
            <small>默认根据目标列类型与唯一值数量识别；仅允许选择与目标数据兼容的任务。</small>
          </label>
          {effectiveTask === "binary_classification" ? (
            <label className="settings-form-field">
              正类 *
              <select
                value={String(decisions.positive_class?.value ?? "")}
                onChange={(event) => onDecision("positive_class", event.target.value, "用户确认该标签为二分类正类。")}
              >
                <option value="">请选择正类</option>
                {positiveClassOptions.map((value) => <option key={value} value={value}>{value}</option>)}
              </select>
              <small>用于 F1、Precision、Recall、ROC / PR 及阈值优化的统一解释。</small>
            </label>
          ) : null}
        </div>
      </section>

      <section className="studio-panel">
        <div className="studio-section-heading">
          <div>
            <span className="studio-kicker">2 · 模型与验证</span>
            <h2 className="settings-section-title">2.1 核心实验参数</h2>
            <p className="settings-section-description">系统默认推荐合适配置，手动修改的字段会记录为“用户设置”。</p>
          </div>
        </div>
        <div className="studio-field-grid">
          <label className="settings-form-field">
            实验名称
            <input
              value={experimentName}
              onChange={(event) => onExperimentName(event.target.value)}
            />
            <small>用于标识本次实验，可在生成方案前修改。</small>
          </label>
          {configurable ? (
            <>
              <OptionSelect
                label={`评价指标${expert ? " *" : ""}`}
                description="用于比较候选模型并选择最佳结果。"
                value={String(decisions.metric?.value ?? NONE)}
                options={metricOptionsByTask[effectiveTask]}
                allowAuto={!expert}
                onChange={(value) =>
                  optionalDecision("metric", value, "用户明确指定评价指标。")
                }
              />
              <OptionSelect
                label={`验证策略${expert ? " *" : ""}`}
                description="决定训练集与验证集的划分方式。"
                value={String(decisions.validation?.value ?? NONE)}
                options={validationOptions}
                allowAuto={!expert}
                onChange={(value) =>
                  optionalDecision(
                    "validation",
                    value,
                    "用户明确指定验证策略。",
                  )
                }
              />
              <OptionSelect
                label={`单轮搜索深度${expert ? " *" : ""}`}
                description="控制每轮模型参数搜索范围；Agent 优化强度控制整个任务的总预算。"
                value={String(decisions.search_budget?.value ?? NONE)}
                options={review.configuration_options.search_budgets}
                allowAuto={!expert}
                onChange={(value) =>
                  optionalDecision(
                    "search_budget",
                    value,
                    "用户明确指定搜索预算。",
                  )
                }
              />
            </>
          ) : null}
        </div>

        <fieldset className="model-option-fieldset compact-selector-fieldset">
          <legend className="settings-section-title">2.2 特征范围</legend>
          <p className="settings-section-description">默认使用目标列和分组列之外的可用字段，也可以手动选择。</p>
          <div className="range-mode-control">
            <label>
              选择方式
              <select
                aria-label="特征范围选择方式"
                value={featureMode}
                onChange={(event) => {
                  const mode = event.target.value;
                  if (mode === "auto") onDecision("features", undefined, "恢复系统默认特征范围。");
                  else if (mode === "all") onDecision("features", [], "用户确认使用全部可用特征。");
                  else setFeatureValues(availableFeatures.map((item) => item.name));
                }}
              >
                <option value="auto">自动使用可用字段</option>
                <option value="manual">手动选择特征</option>
              </select>
            </label>
            <span className="selection-count">{featureMode === "manual" ? `已选择 ${selectedFeatures.length} / ${availableFeatures.length}` : featureMode === "all" ? `全部 ${availableFeatures.length} 个特征` : "系统推荐"}</span>
          </div>
          {featureMode === "manual" ? (
            <>
              <div className="range-selection-toolbar">
                <input
                  aria-label="搜索特征"
                  placeholder="搜索特征名称"
                  value={featureQuery}
                  onChange={(event) => setFeatureQuery(event.target.value)}
                />
                <select
                  aria-label="按类型筛选"
                  value={featureType}
                  onChange={(event) => setFeatureType(event.target.value)}
                >
                  <option value="all">全部类型</option>
                  {featureTypes.map((type) => (
                    <option key={type} value={type}>
                      {type}
                    </option>
                  ))}
                </select>
                <button
                  className="text-button"
                  type="button"
                  onClick={() =>
                    setFeatureValues(availableFeatures.map((item) => item.name))
                  }
                >
                  全选
                </button>
                <button
                  className="text-button"
                  type="button"
                  onClick={() => setFeatureValues([])}
                >
                  清空
                </button>
              </div>
              <div className="model-option-grid feature-option-grid">
                {filteredFeatures.map((feature) => (
                  <label key={feature.name}>
                    <input
                      type="checkbox"
                      checked={selectedFeatures.includes(feature.name)}
                      onChange={(event) =>
                        setFeatureValues(
                          event.target.checked
                            ? [...selectedFeatures, feature.name]
                            : selectedFeatures.filter(
                                (item) => item !== feature.name,
                              ),
                        )
                      }
                    />
                    <span>
                      <strong>{feature.name}</strong>
                      <small>
                        {feature.dtype} · 缺失率{" "}
                        {(feature.missing_ratio * 100).toFixed(1)}%
                      </small>
                    </span>
                  </label>
                ))}
              </div>
            </>
          ) : null}
        </fieldset>

        {configurable ? (
          <fieldset className="model-option-fieldset compact-selector-fieldset">
            <legend className="settings-section-title">2.3 模型范围</legend>
            <p className="settings-section-description">系统默认推荐模型，也可以手动选择候选模型；模型能力仍来自后端统一目录。</p>
            <div className="range-mode-control">
              <label>
                选择方式
                <select
                  aria-label="模型范围选择方式"
                  value={modelMode}
                  onChange={(event) => {
                    const mode = event.target.value as "auto" | "all" | "manual";
                    setModelMode(mode);
                    if (mode === "auto") onDecision("models", undefined, "恢复系统默认模型范围。");
                    else if (mode === "all") onDecision("models", availableModelIds, "用户选择全部当前可用模型。");
                    else if (!selectedModels.length) onDecision("models", availableModelIds, "用户开始手动选择候选模型。");
                  }}
                >
                  <option value="auto">自动推荐模型</option>
                  <option value="all">使用全部可用模型</option>
                  <option value="manual">手动选择模型</option>
                </select>
              </label>
              <span className="selection-count">{modelMode === "manual" ? `已选择 ${selectedModels.length} / ${availableModelIds.length}` : modelMode === "all" ? `全部 ${availableModelIds.length} 个可用模型` : "系统推荐"}</span>
            </div>
            {modelError ? (
              <FeedbackState
                tone="warning"
                compact
                title="模型能力目录暂不可用"
                description={modelError}
              />
            ) : null}
            {modelMode === "manual" ? <><div className="range-selection-toolbar">
              <input aria-label="搜索模型" placeholder="搜索模型名称" value={modelQuery} onChange={(event) => setModelQuery(event.target.value)} />
              <select aria-label="按训练成本筛选" value={modelType} onChange={(event) => setModelType(event.target.value)}>
                <option value="all">全部训练成本</option>
                <option value="low">低训练成本</option>
                <option value="medium">中训练成本</option>
                <option value="high">高训练成本</option>
                <option value="unknown">未知训练成本</option>
              </select>
              <button className="text-button" type="button" onClick={() => onDecision("models", availableModelIds, "用户选择全部当前可用模型。")}>全选</button>
              <button className="text-button" type="button" onClick={() => onDecision("models", [], "用户暂不选择模型。")}>清空</button>
            </div><div className="model-option-grid compact-option-list">
              {filteredModels.map((model) => (
                <label
                  key={model.model_id}
                  className={!model.available ? "unavailable" : ""}
                >
                  <input
                    type="checkbox"
                    disabled={!model.available}
                    checked={selectedModels.includes(model.model_id)}
                    onChange={(event) => {
                      const values = event.target.checked
                        ? [...selectedModels, model.model_id]
                        : selectedModels.filter(
                            (item) => item !== model.model_id,
                          );
                      onDecision(
                        "models",
                        values,
                        "用户明确限定本次实验可使用的模型范围。",
                      );
                    }}
                  />
                  <span>
                    <strong>{model.display_name_cn}</strong>
                    <small>
                      {model.available
                        ? `${capabilityLevelLabel(model.training_cost_level)}训练成本 · ${capabilityLevelLabel(model.memory_level)}内存占用`
                        : `不可用：${model.excluded_reason || "当前环境不支持"}`}
                    </small>
                  </span>
                </label>
              ))}
            </div></> : null}
          </fieldset>
        ) : null}
      </section>

      <section className="studio-panel agent-goal-panel">
        <div className="studio-section-heading">
          <div>
            <span className="studio-kicker">3 · Agent 目标与预算</span>
            <h2>自动优化目标与预算</h2>
            <p>选择优化目标和搜索强度；达到目标、收敛或预算耗尽时自动停止。</p>
          </div>
          <span className="studio-status-pill">默认主流程</span>
        </div>
        <div className="studio-alert success">当前优化模式：{agentMode === "llm_guided" ? "DeepSeek 辅助自动优化" : agentMode === "rule_fallback" ? "规则自动优化（DeepSeek 不可用，已回退）" : "规则自动优化"}</div>
        <p className="studio-note">{agentMode === "llm_guided"
          ? "运行过程中调用 DeepSeek 生成优化建议。建议通过安全检查和执行能力检查后，才可能被 Agent 自动采纳。"
          : agentMode === "rule_fallback"
            ? "DeepSeek 当前不可用，本次任务将使用 AutoLab 内置规则自动优化，不调用 DeepSeek。"
            : "使用 AutoLab 内置规则进行自动优化，不调用 DeepSeek。"}</p>
        {executionMode === "agent_optimization" ? (
          <AgentDraftSettings
            value={agentDraft}
            onChange={onAgentDraft}
            metric={decisions.metric ? String(decisions.metric.value) : null}
          />
        ) : (
          <div className="studio-alert warning">
            当前选择单次验证：只运行一次，不进行 Agent 自动优化。
          </div>
        )}
      </section>

      <details className="studio-panel setup-advanced-panel" open={advancedOpen} onToggle={(event) => setAdvancedOpen(event.currentTarget.open)}>
        <summary>
          <span className="advanced-summary-copy">
            <strong className="settings-section-title">4 · 高级设置</strong>
            <span className="settings-section-description">授权范围、专家调试与其他高级选项</span>
          </span>
          <span className="advanced-summary-chevron" aria-hidden="true" />
        </summary>
        <AgentPermissionSettings value={agentDraft} onChange={onAgentDraft} />
        <fieldset className="model-option-fieldset agent-resource-section advanced-compact-section">
          <legend className="settings-section-title">4.2 部署资源约束</legend>
          <p className="settings-section-description">Flash 限制始终是硬约束；启用后超限模型不会进入最终排名，不依赖优化目标。</p>
          <div className="resource-constraint-grid">
            <ResourceLimit
              label="Flash：模型存储大小上限"
              description="训练后测量完整部署对象的真实序列化大小；超限模型不会进入最终排名。"
              enabled={Boolean(resources.flash_limit_enabled)}
              valueKb={Number(resources.flash_limit_kb || 5120)}
              onEnabled={(enabled) =>
                updateResources({
                  flash_limit_enabled: enabled,
                  flash_limit_kb: enabled
                    ? Number(resources.flash_limit_kb || 5120)
                    : null,
                  ram_limit_enabled: false,
                  ram_limit_kb: null,
                })
              }
              onValue={(value) => updateResources({ flash_limit_kb: value })}
            />
            <div className="resource-limit-card unavailable">
              <div className="resource-limit-heading">
                <strong>RAM：模型运行占用上限</strong>
                <span className="resource-status-label">暂不支持</span>
              </div>
              <p>当前版本无法准确测量目标设备运行 RAM，因此暂不作为实现约束。</p>
              <div className="resource-disabled-state">未启用</div>
              <small>当前暂不支持 RAM 实测，因此不会作为训练或部署过滤条件。</small>
            </div>
          </div>
        </fieldset>
        <section className="advanced-compact-section single-run-entry">
          <h3>专家 / 调试：执行方式</h3>
          <p>默认使用自动优化任务；仅在需要验证当前方案时选择单次运行。</p>
          <div className="execution-mode-grid compact-radio-grid" role="radiogroup" aria-label="专家调试执行方式">
            <label className={executionMode === "agent_optimization" ? "selected" : ""}>
              <input className="compact-card-radio" type="radio" name="execution-mode" checked={executionMode === "agent_optimization"} onChange={() => onExecutionMode("agent_optimization")} />
              <span className="compact-check-indicator" aria-hidden="true">{executionMode === "agent_optimization" ? "✓" : ""}</span>
              <span><strong>自动优化任务（推荐）</strong><small>自动建立 Baseline，并按目标与预算继续优化。</small></span>
            </label>
            <label className={executionMode === "single_run" ? "selected" : ""}>
              <input className="compact-card-radio" type="radio" name="execution-mode" checked={executionMode === "single_run"} onChange={() => onExecutionMode("single_run")} />
              <span className="compact-check-indicator" aria-hidden="true">{executionMode === "single_run" ? "✓" : ""}</span>
              <span><strong>仅运行一次</strong><small>不会进行 Agent 自动优化，适合快速验证当前方案。</small></span>
            </label>
          </div>
        </section>
        <section className="advanced-compact-section advanced-rule-note">
          <h3>自动优化停止规则</h3>
          <p>自动优化会在达到目标、预算耗尽、时间到达上限、连续无明显提升或无合法动作时停止。系统不会自动修改目标字段、分组字段、评价指标、验证策略或其他已锁定字段。</p>
        </section>
      </details>
      {error ? (
        <FeedbackState
          tone="danger"
          title="实验设置还不能生成方案"
          description={error}
        />
      ) : null}
      <div className="studio-actions end">
        <button
          className="primary-button large"
          type="button"
          disabled={loading || readOnly}
          onClick={onGenerate}
        >
          {loading ? "正在生成实验方案…" : "生成详细方案"}
        </button>
      </div>
    </div>
    </fieldset>
  );
}

function ResourceLimit({
  label,
  description,
  enabled,
  valueKb,
  onEnabled,
  onValue,
}: {
  label: string;
  description: string;
  enabled: boolean;
  valueKb: number;
  onEnabled: (value: boolean) => void;
  onValue: (valueKb: number) => void;
}) {
  return (
    <div className={`resource-limit-card${enabled ? " enabled" : ""}`}>
      <div className="resource-limit-heading">
        <strong>{label}</strong>
        <label className="resource-enable-toggle">
          <input
            type="checkbox"
            checked={enabled}
            onChange={(event) => onEnabled(event.target.checked)}
          />
          <span>{enabled ? "已启用" : "启用"}</span>
        </label>
      </div>
      <p>{description}</p>
      {enabled ? (
        <div className="resource-limit-value">
          <label htmlFor="flash-limit-kb">上限</label>
          <div className="resource-input-with-unit">
            <input
              id="flash-limit-kb"
              aria-label="模型文件大小上限（KB）"
              type="number"
              min="1"
              step="1"
              value={valueKb}
              onChange={(event) =>
                onValue(Math.max(1, Number(event.target.value)))
              }
            />
            <span>KB</span>
          </div>
          <small className="resource-conversion">
            约 {(valueKb / 1024).toFixed(valueKb < 1024 ? 2 : 1)} MB
          </small>
          {valueKb < 64 ? (
            <small className="constraint-warning">
              低于 64 KB 很可能排除全部模型，请确认这是设备端的真实限制。
            </small>
          ) : null}
        </div>
      ) : (
        <div className="resource-disabled-state">未启用模型大小过滤</div>
      )}
    </div>
  );
}

const mutableOptions = [
  ["class_imbalance", "少数类与类别不平衡策略"],
  ["models", "候选模型"],
  ["search_space", "搜索预算档位"],
  ["trial_allocation", "试验次数分配（当前仅授权，尚无自动动作）"],
  ["model_complexity", "模型复杂度（当前仅授权，尚无自动动作）"],
] as const;

function metricDirection(metric: string): string {
  return ["rmse", "mae", "mse", "log_loss"].includes(metric.toLowerCase()) ? "越小越好" : "越大越好";
}

function AgentDraftSettings({
  value,
  onChange,
  metric,
}: {
  value: AgentOptimizationDraft;
  onChange: (value: AgentOptimizationDraft) => void;
  metric: string | null;
}) {
  const update = (patch: Partial<AgentOptimizationDraft>) =>
    onChange({ ...value, ...patch });
  const selectTemplate = (template: AgentOptimizationDraft["template"]) =>
    update({
      template,
      considerStability:
        template === "stability" || template === "deployment"
          ? true
          : value.considerStability,
      authorizationConfirmed: true,
    });
  const selectStrength = (strength: AgentOptimizationDraft["strength"]) =>
    update({
      strength,
      ...(strength === "quick"
        ? { maxRounds: 2, maxTotalTrials: 30 }
        : strength === "standard"
          ? { maxRounds: 3, maxTotalTrials: 100 }
          : {}),
      authorizationConfirmed: true,
    });
  const roundError =
    !Number.isInteger(value.maxRounds) ||
    value.maxRounds < 1 ||
    value.maxRounds > 3;
  const trialError =
    !Number.isInteger(value.maxTotalTrials) ||
    value.maxTotalTrials < 1 ||
    value.maxTotalTrials > 100;
  const runtimeError =
    !Number.isFinite(value.maxRuntimeMinutes) || value.maxRuntimeMinutes < 1;
  return (
    <div className="agent-draft-settings">
      <fieldset className="optimization-template-fieldset">
        <legend className="settings-section-title">3.1 优化目标</legend>
        <div
          className="optimization-template-grid"
          role="radiogroup"
          aria-label="优化目标"
        >
          {(
            [
              ["performance", "性能优先", "优先提升主指标"],
              ["stability", "稳定性优先", "限制 Fold 波动恶化"],
              ["minority", "少数类优先", "防止少数类与最差类别 Recall 明显恶化"],
              ["deployment", "部署优先", "先满足 Flash 等硬约束，再偏好更小、更稳的可行模型"],
            ] as const
          ).map(([id, label, description]) => (
            <label className={value.template === id ? "selected" : ""} key={id}>
              <input
                className="optimization-target-radio"
                type="radio"
                name="optimization-template"
                checked={value.template === id}
                onChange={() => selectTemplate(id)}
              />
              <span
                className="optimization-target-indicator"
                aria-hidden="true"
              >
                {value.template === id ? "✓" : ""}
              </span>
              <span>
                <strong>{label}</strong>
                <small>{description}</small>
              </span>
            </label>
          ))}
        </div>
      </fieldset>
      <div className="agent-budget-heading">
        <div><strong className="settings-section-title">3.2 优化强度</strong><small className="settings-section-description">优化强度会影响搜索范围和运行时间；自定义模式下可以调整 Round、Trial 和运行时间。</small></div>
      </div>
      <div className="metric-source-strip" role="note" aria-label="评价指标来源">
        <span>评价指标 · 来自 2.1</span>
        <strong>{metric ? metricLabel(metric) : "系统推荐（将在详细方案中锁定）"}</strong>
        <small>{metric ? `优化方向：${metricDirection(metric)}` : "生成详细方案后显示真实指标和优化方向。"}</small>
      </div>
      <div className="studio-field-grid agent-draft-fields">
        <label>
          停止目标值（可选）
          <input
            type="number"
            step="0.001"
            value={value.targetValue ?? ""}
            onChange={(event) =>
              update({
                targetValue:
                  event.target.value === "" ? null : Number(event.target.value),
                authorizationConfirmed: true,
              })
            }
          />
          <small>达到目标会立即停止；留空则持续优化到收敛或预算耗尽。</small>
        </label>
        <label>
          优化强度
          <select
            value={value.strength}
            onChange={(event) =>
              selectStrength(
                event.target.value as AgentOptimizationDraft["strength"],
              )
            }
          >
            <option value="quick">快速 · 2 轮 / 30 Trial</option>
            <option value="standard">标准 · 3 轮 / 100 Trial</option>
            <option value="advanced">自定义</option>
          </select>
          <small>快速与标准使用系统预算；自定义时可调整 Round、Trial 和运行时间。</small>
        </label>
      </div>
      {value.strength !== "advanced" ? (
        <div className="agent-budget-summary" role="status">
          <strong>{value.strength === "quick" ? "快速预算" : "标准预算"}</strong>
          <span>{value.maxRounds} Round · {value.maxTotalTrials} Trial · 最长 {value.maxRuntimeMinutes} 分钟</span>
        </div>
      ) : <div className="studio-field-grid agent-fixed-budget-grid agent-custom-budget-grid">
        <label>
          最大优化轮次
          <input
            type="number"
            min="1"
            max="3"
            value={value.maxRounds}
            aria-invalid={roundError}
            onChange={(event) =>
              update({
                maxRounds: Number(event.target.value),
                strength: "advanced",
                authorizationConfirmed: true,
              })
            }
          />
          <small className={roundError ? "field-error" : ""}>
            {roundError ? "请输入 1–3 的整数。" : "包含第 1 轮 Baseline"}
          </small>
        </label>
        <label>
          最大 Trial
          <input
            type="number"
            min="1"
            max="100"
            value={value.maxTotalTrials}
            aria-invalid={trialError}
            onChange={(event) =>
              update({
                maxTotalTrials: Number(event.target.value),
                authorizationConfirmed: true,
              })
            }
          />
          <small className={trialError ? "field-error" : ""}>
            {trialError
              ? "请输入 1–100 的整数。"
              : "整个 Session 的总搜索规模上限"}
          </small>
        </label>
        <label>
          最长运行时间（分钟）
          <input
            type="number"
            min="1"
            value={value.maxRuntimeMinutes}
            aria-invalid={runtimeError}
            onChange={(event) =>
              update({
                maxRuntimeMinutes: Number(event.target.value),
                authorizationConfirmed: true,
              })
            }
          />
          <small className={runtimeError ? "field-error" : ""}>
            {runtimeError
              ? "请输入至少 1 分钟。"
              : "当前轮完成后停止，不再启动下一轮"}
          </small>
        </label>
      </div>}
    </div>
  );
}

function AgentPermissionSettings({
  value,
  onChange,
}: {
  value: AgentOptimizationDraft;
  onChange: (value: AgentOptimizationDraft) => void;
}) {
  const update = (patch: Partial<AgentOptimizationDraft>) =>
    onChange({ ...value, ...patch });
  const invalidBudget =
    !Number.isInteger(value.maxRounds) ||
    value.maxRounds < 1 ||
    value.maxRounds > 3 ||
    !Number.isInteger(value.maxTotalTrials) ||
    value.maxTotalTrials < 1 ||
    value.maxTotalTrials > 100 ||
    !Number.isFinite(value.maxRuntimeMinutes) ||
    value.maxRuntimeMinutes < 1;

  return (
    <section className="advanced-compact-section agent-permission-details">
      <h3>Agent 授权范围</h3>
      <p>默认采用当前安全白名单；修改后仍受 Policy Gate 和锁定字段边界约束。</p>
      <div className="permission-scope-grid">
        <fieldset className="permission-draft">
          <legend>Agent 允许调整</legend>
          {mutableOptions.map(([field, label]) => (
            <label key={field}>
              <input
                type="checkbox"
                checked={value.mutableFields.includes(field)}
                onChange={() =>
                  update({
                    mutableFields: value.mutableFields.includes(field)
                      ? value.mutableFields.filter((item) => item !== field)
                      : [...value.mutableFields, field],
                    authorizationConfirmed: true,
                  })
                }
              />
              {label}
            </label>
          ))}
        </fieldset>
        <fieldset className="permission-draft locked">
          <legend>Agent 绝不修改</legend>
          {["数据集", "目标变量", "分组字段", "特征语义", "评价指标", "验证策略"].map(
            (label) => <span key={label}>{label}</span>,
          )}
        </fieldset>
      </div>
      <div className="compact-constraint-row">
        <strong>附加优化约束</strong>
        <label>
          <input
            type="checkbox"
            checked={value.considerStability}
            onChange={(event) =>
              update({
                considerStability: event.target.checked,
                authorizationConfirmed: true,
              })
            }
          />
          考虑 Fold 稳定性
        </label>
        <small>Flash 限制由高级设置中的部署资源约束控制；启用后自动作为硬约束，无需重复授权。</small>
      </div>
      <label className="compact-authorization-check" id="agent-authorization-confirmation">
        <input
          type="checkbox"
          disabled={invalidBudget}
          checked={value.authorizationConfirmed}
          onChange={(event) =>
            update({ authorizationConfirmed: event.target.checked })
          }
        />
        <span>
          <strong>确认自动优化目标与授权范围</strong>
          <small>系统默认确认当前目标、预算和权限边界；你仍可手动取消。真正启动仍在“详细方案”页完成。</small>
        </span>
      </label>
    </section>
  );
}

function OptionSelect({
  label,
  description,
  value,
  options,
  allowAuto,
  onChange,
}: {
  label: string;
  description?: string;
  value: string;
  options: AIReview["configuration_options"]["metrics"];
  allowAuto: boolean;
  onChange: (value: string) => void;
}) {
  return (
    <label className="settings-form-field">
      {label}
      <select value={value} onChange={(event) => onChange(event.target.value)}>
        <option value={NONE}>{allowAuto ? "采用推荐方案" : "请选择"}</option>
        {options.map((option) => (
          <option key={option.value} value={option.value} disabled={option.available === false}>
            {option.label}{option.available === false && option.unavailable_reason ? `（${option.unavailable_reason}）` : ""}
          </option>
        ))}
      </select>
      {description ? <small>{description}</small> : null}
    </label>
  );
}

function inferDetailedTask(rows: number, dtype?: string, uniqueCount?: number): DetailedTaskType {
  if (!dtype || uniqueCount === undefined) return "binary_classification";
  const normalized = dtype.toLowerCase();
  const categorical = ["string", "category", "bool", "object"].includes(normalized) ||
    (normalized === "int" && uniqueCount <= Math.max(10, Math.floor(rows * 0.2)));
  if (!categorical) return "regression";
  return uniqueCount === 2 ? "binary_classification" : "multiclass_classification";
}

function canUseMulticlass(rows: number, dtype?: string, uniqueCount?: number): boolean {
  if (uniqueCount === undefined || uniqueCount < 3) return false;
  return !isNumericType(dtype) || uniqueCount <= Math.max(50, Math.floor(rows * 0.2));
}

function isNumericType(dtype?: string): boolean {
  return Boolean(dtype && ["int", "integer", "float", "float64", "float32", "number", "decimal"].includes(dtype.toLowerCase()));
}

function taskTypeLabel(task: DetailedTaskType): string {
  return {
    binary_classification: "二分类",
    multiclass_classification: "多分类",
    regression: "回归",
  }[task];
}
