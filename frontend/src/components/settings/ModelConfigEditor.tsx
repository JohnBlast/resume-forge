import { useState, useEffect } from "react";
import {
  modelConfigApi,
  type ModelConfig,
  type TaskConfig,
} from "@/api/modelConfig";
import toast from "react-hot-toast";
import { Select } from "@/components/common/Select";
import { PageLoadingSkeleton } from "@/components/common/Skeleton";

const TASK_LABELS: Record<string, string> = {
  generation: "Generation",
  checker: "Checker",
  reviewer: "HR Reviewer",
  bullet_improvement: "Bullet Improvement",
  qa: "Q&A Generator",
};

const MODEL_SUGGESTIONS = [
  "claude-sonnet-4-20250514",
  "claude-3-5-sonnet-20241022",
  "gpt-4o",
  "gpt-4o-mini",
];

function TaskCard({
  task,
  config,
  onSave,
  onReset,
  isSaving,
}: {
  task: string;
  config: TaskConfig;
  onSave: (data: Partial<TaskConfig>) => void;
  onReset: () => void;
  isSaving: boolean;
}) {
  const [provider, setProvider] = useState(config.provider);
  const [model, setModel] = useState(config.model);
  const [temperature, setTemperature] = useState(config.temperature);
  const [maxTokens, setMaxTokens] = useState(config.max_tokens);

  useEffect(() => {
    setProvider(config.provider);
    setModel(config.model);
    setTemperature(config.temperature);
    setMaxTokens(config.max_tokens);
  }, [config]);

  const handleSave = () => {
    onSave({ provider, model, temperature, max_tokens: maxTokens });
  };

  const hasChanges =
    provider !== config.provider ||
    model !== config.model ||
    temperature !== config.temperature ||
    maxTokens !== config.max_tokens;

  return (
    <div className="bg-surface-container-low rounded-2xl p-4 space-y-4">
      <h3 className="font-headline font-bold text-on-surface">
        {TASK_LABELS[task] || task}
      </h3>
      <div className="grid gap-4 sm:grid-cols-2">
        <div>
          <label className="block text-[10px] font-bold text-outline uppercase tracking-wider mb-1">
            Provider
          </label>
          <Select
            value={provider}
            onChange={setProvider}
            options={[
              { value: "anthropic", label: "Anthropic" },
              { value: "openai", label: "OpenAI" },
            ]}
          />
        </div>
        <div>
          <label className="block text-[10px] font-bold text-outline uppercase tracking-wider mb-1">
            Model
          </label>
          <input
            type="text"
            value={model}
            onChange={(e) => setModel(e.target.value)}
            list={`model-list-${task}`}
            className="w-full bg-surface-container-lowest border-none rounded-xl px-4 py-2.5 text-sm font-mono"
          />
          <datalist id={`model-list-${task}`}>
            {MODEL_SUGGESTIONS.map((m) => (
              <option key={m} value={m} />
            ))}
          </datalist>
        </div>
        <div>
          <label className="block text-[10px] font-bold text-outline uppercase tracking-wider mb-1">
            Temperature (0–1)
          </label>
          <div className="flex items-center gap-2">
            <input
              type="range"
              min="0"
              max="1"
              step="0.05"
              value={temperature}
              onChange={(e) => setTemperature(parseFloat(e.target.value))}
              className="flex-1"
            />
            <span className="text-sm font-mono w-12">{temperature}</span>
          </div>
        </div>
        <div>
          <label className="block text-[10px] font-bold text-outline uppercase tracking-wider mb-1">
            Max tokens
          </label>
          <input
            type="number"
            min="256"
            max="128000"
            step="256"
            value={maxTokens}
            onChange={(e) => setMaxTokens(parseInt(e.target.value, 10) || 4096)}
            className="w-full bg-surface-container-lowest border-none rounded-xl px-4 py-2.5 text-sm"
          />
        </div>
      </div>
      <div className="flex gap-2">
        <button
          onClick={handleSave}
          disabled={!hasChanges || isSaving}
          className="px-4 py-2 bg-gradient-to-br from-primary to-primary-container text-white rounded-xl font-semibold disabled:opacity-50"
        >
          Save
        </button>
        <button
          onClick={onReset}
          disabled={isSaving}
          className="px-4 py-2 bg-surface-container-low rounded-xl font-medium hover:bg-surface-container disabled:opacity-50"
        >
          Reset to Default
        </button>
      </div>
    </div>
  );
}

export default function ModelConfigEditor() {
  const [config, setConfig] = useState<ModelConfig | null>(null);
  const [loading, setLoading] = useState(true);
  const [savingTask, setSavingTask] = useState<string | null>(null);

  const fetchConfig = async () => {
    setLoading(true);
    try {
      const data = await modelConfigApi.get();
      setConfig(data);
    } catch (e) {
      toast.error((e as Error).message);
      setConfig({});
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchConfig();
  }, []);

  const handleSave = async (task: string, data: Partial<TaskConfig>) => {
    setSavingTask(task);
    try {
      const updated = await modelConfigApi.update(task, data);
      setConfig((prev) => (prev ? { ...prev, [task]: updated } : { [task]: updated }));
      toast.success("Settings saved");
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      setSavingTask(null);
    }
  };

  const handleReset = async (task: string) => {
    setSavingTask(task);
    try {
      const updated = await modelConfigApi.reset(task);
      setConfig(updated);
      toast.success("Reset to defaults");
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      setSavingTask(null);
    }
  };

  const handleResetAll = async () => {
    setLoading(true);
    try {
      const updated = await modelConfigApi.reset();
      setConfig(updated);
      toast.success("All settings reset to defaults");
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      setLoading(false);
    }
  };

  if (loading) {
    return <PageLoadingSkeleton />;
  }

  return (
    <div className="space-y-6 max-w-2xl">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="font-headline text-xl font-bold">Model Config</h2>
          <p className="text-sm text-on-surface-variant mt-1">
            Configure LLM provider, model, temperature, and max tokens per task.
          </p>
        </div>
        <button
          onClick={handleResetAll}
          className="px-4 py-2 bg-surface-container-low rounded-xl font-medium hover:bg-surface-container"
        >
          Reset All to Defaults
        </button>
      </div>
      <div className="space-y-4">
        {["generation", "checker", "reviewer", "bullet_improvement", "qa"].map(
          (task) =>
            config?.[task] && (
              <TaskCard
                key={task}
                task={task}
                config={config[task]}
                onSave={(data) => handleSave(task, data)}
                onReset={() => handleReset(task)}
                isSaving={savingTask === task}
              />
            )
        )}
      </div>
    </div>
  );
}
