import { PlugZap } from "lucide-react";
import { FormEvent, useEffect, useState } from "react";

import { getSettings, testConnection } from "../api/client";
import { FormSectionCard } from "../components/FormSectionCard";
import { PageHeader } from "../components/PageHeader";
import type { SettingsPreview } from "../types/p0";

const defaultSettings: SettingsPreview = {
  agent_mode: "rule",
  provider: "rule_based",
  base_url: "",
  api_key: "",
  model: "",
  temperature: 0.2,
  timeout: 60
};

export function SettingsPage() {
  const [settings, setSettings] = useState<SettingsPreview>(defaultSettings);
  const [message, setMessage] = useState<string | null>(null);

  useEffect(() => {
    void getSettings()
      .then(setSettings)
      .catch(() => setSettings(defaultSettings));
  }, []);

  async function handleTest(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const response = await testConnection(settings);
    setMessage(response.message);
  }

  return (
    <section className="page-stack settings-page">
      <PageHeader title="设置" description="当前使用可解释规则引擎，不接入大语言模型。" />

      {message ? <div className="alert warning">{message}</div> : null}

      <form className="workbench-form" onSubmit={(event) => void handleTest(event)}>
        <FormSectionCard title="Agent 模式">
          <div className="segmented wide">
            {[
              ["auto", "自动模式"],
              ["rule", "规则模式"],
              ["llm", "LLM 模式"]
            ].map(([value, label]) => (
              <button
                key={value}
                className={settings.agent_mode === value ? "selected" : ""}
                type="button"
                onClick={() => setSettings((current) => ({ ...current, agent_mode: value as SettingsPreview["agent_mode"] }))}
              >
                {label}
              </button>
            ))}
          </div>
        </FormSectionCard>

        <FormSectionCard title="Provider">
          <div className="form-grid two">
            <label>
              Provider
              <select
                value={settings.provider}
                onChange={(event) =>
                  setSettings((current) => ({ ...current, provider: event.target.value as SettingsPreview["provider"] }))
                }
              >
                <option value="rule_based">rule_based</option>
                <option value="openai_compatible">openai_compatible</option>
                <option value="anthropic">anthropic</option>
                <option value="ollama">ollama</option>
              </select>
            </label>
            <label>
              Base URL
              <input
                value={settings.base_url}
                placeholder="https://api.example.com/v1"
                onChange={(event) => setSettings((current) => ({ ...current, base_url: event.target.value }))}
              />
            </label>
            <label>
              API Key
              <input
                value={settings.api_key}
                placeholder="P0 placeholder"
                type="password"
                onChange={(event) => setSettings((current) => ({ ...current, api_key: event.target.value }))}
              />
            </label>
            <label>
              Model
              <input
                value={settings.model}
                placeholder="model name"
                onChange={(event) => setSettings((current) => ({ ...current, model: event.target.value }))}
              />
            </label>
            <label>
              Temperature
              <input
                value={settings.temperature}
                min={0}
                max={2}
                step={0.1}
                type="number"
                onChange={(event) => setSettings((current) => ({ ...current, temperature: Number(event.target.value) }))}
              />
            </label>
            <label>
              Timeout
              <input
                value={settings.timeout}
                min={1}
                type="number"
                onChange={(event) => setSettings((current) => ({ ...current, timeout: Number(event.target.value) }))}
              />
            </label>
          </div>
        </FormSectionCard>

        <div className="bottom-action left">
          <button className="primary-button" type="submit">
            <PlugZap size={16} />
            测试连接
          </button>
        </div>
      </form>
    </section>
  );
}
