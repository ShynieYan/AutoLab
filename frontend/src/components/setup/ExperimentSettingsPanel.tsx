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
import { capabilityLevelLabel } from "../presentation/displayLabels";
import { ControlModeSelector } from "./ControlModeSelector";

const NONE = "__none__";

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
    controlMode,
    decisions,
    experimentName,
    error,
    loading,
    executionMode,
    agentDraft,
    onControlMode,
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
  const [agentMode, setAgentMode] = useState<LLMSettings["agent_mode_effective"]>("rule_based");

  useEffect(() => {
    let active = true;
    void getModelCapabilities(
      review.dataset_facts.task_type === "regression"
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
  }, [review.dataset_facts.task_type]);

  useEffect(() => {
    void getLLMSettings().then((value) => setAgentMode(value.agent_mode_effective)).catch(() => setAgentMode("rule_based"));
  }, []);

  const targetQuestion = review.questions.find(
    (item) => item.question_code === "CONFIRM_TARGET",
  );
  const groupQuestion = review.questions.find(
    (item) => item.question_code === "CONFIRM_GROUP",
  );
  const configurable = controlMode !== "ai_auto";
  const expert = controlMode === "expert";
  const selectedModels = Array.isArray(decisions.models?.value)
    ? (decisions.models!.value as string[])
    : [];
  const selectedFeatures = Array.isArray(decisions.features?.value)
    ? (decisions.features!.value as string[])
    : [];
  const featureMode = selectedFeatures.length ? "manual" : "all";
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
        task_type: "classification",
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

  const updateResources = (update: Record<string, unknown>) =>
    onDecision(
      "resource_constraints",
      { ...resources, ...update },
      "用户明确设置模型部署约束。",
    );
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
      <section className="studio-panel semantic-panel">
        <div className="studio-section-heading">
          <div>
            <span className="studio-kicker">第一层 · 数据定义</span>
            <h2>确认目标变量与分组语义</h2>
            <p>业务语义由用户确认，规则引擎不会替代该判断。</p>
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
            <div className="semantic-empty">
              <strong>未检测到疑似分组字段</strong>
              <p>当前方案默认不启用分组验证。</p>
            </div>
          )}
        </div>
      </section>

      <section className="studio-panel">
        <div className="studio-section-heading">
          <div>
            <span className="studio-kicker">第二层 · 实验控制</span>
            <h2>确定你与 AutoLab 的设置分工</h2>
          </div>
        </div>
        <ControlModeSelector value={controlMode} onChange={onControlMode} />
      </section>

      <section className="studio-panel">
        <div className="studio-section-heading">
          <div>
            <span className="studio-kicker">第三层 · 核心算法设置</span>
            <h2>
              {configurable
                ? "设置需要锁定的实验参数"
                : "由规则引擎生成实验方案"}
            </h2>
            <p>
              未指定字段由规则引擎推荐；所有决定都会在详细方案中展示来源和依据。
            </p>
          </div>
        </div>
        <div className="studio-field-grid">
          <label>
            实验名称
            <input
              value={experimentName}
              onChange={(event) => onExperimentName(event.target.value)}
            />
          </label>
          {configurable ? (
            <>
              <OptionSelect
                label={`评价指标${expert ? " *" : ""}`}
                value={String(decisions.metric?.value ?? NONE)}
                options={review.configuration_options.metrics}
                allowAuto={!expert}
                onChange={(value) =>
                  optionalDecision("metric", value, "用户明确指定评价指标。")
                }
              />
              <OptionSelect
                label={`验证策略${expert ? " *" : ""}`}
                value={String(decisions.validation?.value ?? NONE)}
                options={review.configuration_options.validations}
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
                label={`搜索预算${expert ? " *" : ""}`}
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

        <fieldset className="model-option-fieldset">
          <legend>特征范围</legend>
          <div className="feature-mode-row">
            <label>
              <input
                type="radio"
                name="feature-mode"
                checked={featureMode === "all"}
                onChange={() =>
                  onDecision("features", [], "用户确认使用全部可用特征。")
                }
              />
              <span>全部特征</span>
            </label>
            <label>
              <input
                type="radio"
                name="feature-mode"
                checked={featureMode === "manual"}
                onChange={() =>
                  setFeatureValues(availableFeatures.map((item) => item.name))
                }
              />
              <span>手动选择</span>
            </label>
          </div>
          {featureMode === "manual" ? (
            <>
              <div className="studio-actions compact">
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
                <strong>
                  已选 {selectedFeatures.length} / {availableFeatures.length}
                </strong>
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
          <fieldset className="model-option-fieldset">
            <legend>模型范围{expert ? " *" : "（可选）"}</legend>
            <p>模型能力来自后端统一目录，不可用模型会保留并说明原因。</p>
            <div className="model-selection-toolbar">
              <button
                className="text-button"
                type="button"
                onClick={() =>
                  onDecision(
                    "models",
                    availableModelIds,
                    "用户选择全部当前可用模型。",
                  )
                }
              >
                全部选择
              </button>
              <button
                className="text-button"
                type="button"
                onClick={() => onDecision("models", [], "用户暂不选择模型。")}
              >
                全部取消
              </button>
              <button
                className="text-button"
                type="button"
                onClick={() =>
                  onDecision("models", undefined, "恢复系统默认模型范围。")
                }
              >
                恢复默认
              </button>
              <strong>
                {decisions.models
                  ? `已选 ${selectedModels.length} / ${availableModelIds.length}`
                  : "当前使用系统默认范围"}
              </strong>
            </div>
            {modelError ? (
              <FeedbackState
                tone="warning"
                compact
                title="模型能力目录暂不可用"
                description={modelError}
              />
            ) : null}
            <div className="model-option-grid">
              {modelOptions.map((model) => (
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
            </div>
          </fieldset>
        ) : null}
      </section>

      <section className="studio-panel agent-goal-panel">
        <div className="studio-section-heading">
          <div>
            <span className="studio-kicker">第四层 · 自动优化目标</span>
            <h2>设置 Agent 的目标与预算</h2>
            <p>
              默认执行多轮自动优化；Baseline
              达标时立即结束，否则在授权预算内继续尝试。
            </p>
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
            metric={String(
              decisions.metric?.value ??
                review.configuration_options.metrics[0]?.value ??
                (review.dataset_facts.task_type === "regression"
                  ? "rmse"
                  : "macro_f1"),
            )}
          />
        ) : (
          <div className="studio-alert warning">
            当前选择单次验证：只运行一次，不进行 Agent 自动优化。
          </div>
        )}
        <details className="single-run-entry">
          <summary>专家 / 调试：执行方式</summary>
          <div className="execution-mode-grid">
            <label
              className={
                executionMode === "agent_optimization" ? "selected" : ""
              }
            >
              <input
                type="radio"
                name="execution-mode"
                checked={executionMode === "agent_optimization"}
                onChange={() => onExecutionMode("agent_optimization")}
              />
              <span>
                <strong>自动优化任务（推荐）</strong>
                <small>自动建立 Baseline，并按目标与预算继续优化。</small>
              </span>
            </label>
            <label className={executionMode === "single_run" ? "selected" : ""}>
              <input
                type="radio"
                name="execution-mode"
                checked={executionMode === "single_run"}
                onChange={() => onExecutionMode("single_run")}
              />
              <span>
                <strong>仅运行一次</strong>
                <small>不会进行 Agent 自动优化，适合快速验证当前方案。</small>
              </span>
            </label>
          </div>
        </details>
      </section>

      <details className="studio-panel setup-advanced-panel">
        <summary>
          <strong>高级设置</strong>
          <span>设备部署约束</span>
        </summary>
        <fieldset className="model-option-fieldset">
          <legend>设备部署约束</legend>
          <p>仅关注医疗设备部署所需的 Flash 与 RAM，单位均为 KB。</p>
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
            <div className="resource-limit-control">
              <label>
                <span>
                  <strong>RAM：模型运行占用上限</strong>
                  <small>
                    当前版本无法准确测量目标医疗设备的运行
                    RAM，因此不作为已实现硬约束。
                  </small>
                </span>
                <input type="checkbox" disabled checked={false} />
              </label>
              <small className="constraint-warning">
                P1.6 暂不支持启用 RAM 限制，也不会用 DataFrame
                或训练进程内存替代。
              </small>
            </div>
          </div>
        </fieldset>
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
    <div className="resource-limit-control">
      <label>
        <span>
          <strong>{label}</strong>
          <small>{description}</small>
        </span>
        <input
          type="checkbox"
          checked={enabled}
          onChange={(event) => onEnabled(event.target.checked)}
        />
      </label>
      {enabled ? (
        <label>
          上限
          <div className="resource-input-with-unit">
            <input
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
          <small>
            约 {(valueKb / 1024).toFixed(valueKb < 1024 ? 2 : 1)} MB
          </small>
          {valueKb < 64 ? (
            <small className="constraint-warning">
              低于 64 KB 很可能排除全部模型，请确认这是设备端的真实限制。
            </small>
          ) : null}
        </label>
      ) : null}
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

function AgentDraftSettings({
  value,
  onChange,
  metric,
}: {
  value: AgentOptimizationDraft;
  onChange: (value: AgentOptimizationDraft) => void;
  metric: string;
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
      considerModelSize:
        template === "deployment"
          ? true
          : template === "performance"
            ? false
            : value.considerModelSize,
      authorizationConfirmed: false,
    });
  const selectStrength = (strength: AgentOptimizationDraft["strength"]) =>
    update({
      strength,
      ...(strength === "quick"
        ? { maxRounds: 2, maxTotalTrials: 30 }
        : strength === "standard"
          ? { maxRounds: 3, maxTotalTrials: 100 }
          : {}),
      authorizationConfirmed: false,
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
        <legend>优化目标模板</legend>
        <div className="optimization-template-grid">
          {(
            [
              ["performance", "性能优先", "优先提升主指标"],
              ["stability", "稳定性优先", "限制 Fold 波动恶化"],
              ["minority", "少数类优先", "防止少数类与最差类别 Recall 明显恶化"],
              ["deployment", "部署优先", "同时考虑模型大小约束"],
              ["custom", "自定义", "自行组合目标与预算"],
            ] as const
          ).map(([id, label, description]) => (
            <label className={value.template === id ? "selected" : ""} key={id}>
              <input
                type="radio"
                name="optimization-template"
                checked={value.template === id}
                onChange={() => selectTemplate(id)}
              />
              <span>
                <strong>{label}</strong>
                <small>{description}</small>
              </span>
            </label>
          ))}
        </div>
      </fieldset>
      <div className="studio-field-grid agent-draft-fields">
        <label>
          优化指标
          <input value={metric} disabled />
          <small>来源：实验设计，Session 内保持锁定。</small>
        </label>
        <label>
          主指标目标值（可选）
          <input
            type="number"
            step="0.001"
            value={value.targetValue ?? ""}
            onChange={(event) =>
              update({
                targetValue:
                  event.target.value === "" ? null : Number(event.target.value),
                authorizationConfirmed: false,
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
            <option value="advanced">高级自定义</option>
          </select>
        </label>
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
                authorizationConfirmed: false,
              })
            }
          />
          <small className={roundError ? "field-error" : ""}>
            {roundError ? "请输入 1–3 的整数。" : "包含第 1 轮 Baseline"}
          </small>
        </label>
        {value.strength === "advanced" ? (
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
                  authorizationConfirmed: false,
                })
              }
            />
            <small className={trialError ? "field-error" : ""}>
              {trialError
                ? "请输入 1–100 的整数。"
                : "整个 Session 的总搜索规模上限"}
            </small>
          </label>
        ) : null}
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
                authorizationConfirmed: false,
              })
            }
          />
          <small className={runtimeError ? "field-error" : ""}>
            {runtimeError
              ? "请输入至少 1 分钟。"
              : "当前轮完成后停止，不再启动下一轮"}
          </small>
        </label>
      </div>
      <div className="optimization-guardrails">
        <label>
          <input
            type="checkbox"
            checked={value.considerStability}
            onChange={(e) =>
              update({
                considerStability: e.target.checked,
                authorizationConfirmed: false,
              })
            }
          />
          <span>
            <strong>考虑稳定性</strong>
            <small>CV 波动明显恶化时不无条件晋升。</small>
          </span>
        </label>
        <label>
          <input
            type="checkbox"
            checked={value.considerModelSize}
            onChange={(e) =>
              update({
                considerModelSize: e.target.checked,
                authorizationConfirmed: false,
              })
            }
          />
          <span>
            <strong>考虑模型大小约束</strong>
            <small>Flash 硬约束不满足时不得晋升。</small>
          </span>
        </label>
      </div>
      <details className="agent-permission-details">
        <summary>Agent 授权范围（高级）</summary>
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
                      authorizationConfirmed: false,
                    })
                  }
                />
                {label}
              </label>
            ))}
          </fieldset>
          <fieldset className="permission-draft locked">
            <legend>Agent 绝不修改</legend>
            {[
              "数据集",
              "目标变量",
              "分组字段",
              "特征语义",
              "评价指标",
              "验证策略",
            ].map((label) => (
              <span key={label}>{label}</span>
            ))}
          </fieldset>
        </div>
      </details>
      <label className="authorization-check">
        <input
          type="checkbox"
          disabled={roundError || trialError || runtimeError}
          checked={value.authorizationConfirmed}
          onChange={(event) =>
            update({ authorizationConfirmed: event.target.checked })
          }
        />
        <span>
          <strong>确认自动优化目标与授权范围</strong>
          <small>
            最多 {value.maxRounds} 轮、{value.maxTotalTrials}{" "}
            Trial；不会自动增加预算或修改锁定字段。
          </small>
        </span>
      </label>
    </div>
  );
}

function OptionSelect({
  label,
  value,
  options,
  allowAuto,
  onChange,
}: {
  label: string;
  value: string;
  options: AIReview["configuration_options"]["metrics"];
  allowAuto: boolean;
  onChange: (value: string) => void;
}) {
  return (
    <label>
      {label}
      <select value={value} onChange={(event) => onChange(event.target.value)}>
        <option value={NONE}>{allowAuto ? "采用推荐方案" : "请选择"}</option>
        {options.map((option) => (
          <option key={option.value} value={option.value}>
            {option.label}
          </option>
        ))}
      </select>
    </label>
  );
}
