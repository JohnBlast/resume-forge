import { useMemo } from "react";
import { Plus, Trash2 } from "lucide-react";
import { cn } from "@/utils/cn";

const MAX_QUESTIONS = 10;

/** Trim, drop empty rows, cap at API limit. */
export function normalizeQuestionsForApi(rows: string[]): string[] {
  return rows.map((s) => s.trim()).filter((s) => s.length > 0).slice(0, MAX_QUESTIONS);
}

type Props = {
  /** One string per question box; empty strings are ignored when sending. */
  value: string[];
  onChange: (rows: string[]) => void;
  disabled?: boolean;
};

export default function QAQuestionInput({ value, onChange, disabled }: Props) {
  const filledCount = useMemo(() => normalizeQuestionsForApi(value).length, [value]);

  const setRow = (index: number, text: string) => {
    const next = [...value];
    next[index] = text;
    onChange(next);
  };

  const addRow = () => {
    if (value.length >= MAX_QUESTIONS) return;
    onChange([...value, ""]);
  };

  const removeRow = (index: number) => {
    if (value.length <= 1) return;
    onChange(value.filter((_, i) => i !== index));
  };

  return (
    <div className="space-y-3">
      <div>
        <label className="block text-sm font-medium text-on-surface">Application questions</label>
        <p className="text-xs text-on-surface-variant mt-1">
          Use one box per question or essay prompt. If a prompt has bullet sub-questions, keep the whole thing in{" "}
          <span className="font-medium text-on-surface/90">one</span> box so you get one coherent answer.
        </p>
      </div>

      <div className="space-y-3">
        {value.map((row, i) => (
          <div key={i} className="flex gap-2 items-start">
            <div className="flex-1 min-w-0 space-y-1">
              <span className="text-xs font-medium text-on-surface-variant">Question {i + 1}</span>
              <textarea
                className={cn(
                  "w-full min-h-[100px] rounded-xl border border-outline-variant/30 bg-surface px-3 py-2 text-sm",
                  "text-on-surface placeholder:text-on-surface-variant/70",
                  "focus:outline-none focus:ring-2 focus:ring-primary/40 disabled:opacity-50"
                )}
                placeholder="Paste or type the full prompt here (including any bullet lists under it)."
                value={row}
                disabled={disabled}
                onChange={(e) => setRow(i, e.target.value)}
              />
            </div>
            {value.length > 1 && (
              <button
                type="button"
                onClick={() => removeRow(i)}
                disabled={disabled}
                className="mt-6 p-2 rounded-lg text-on-surface-variant hover:bg-surface-container-low hover:text-red-600 dark:hover:text-red-400 disabled:opacity-40"
                aria-label={`Remove question ${i + 1}`}
              >
                <Trash2 className="w-4 h-4" />
              </button>
            )}
          </div>
        ))}
      </div>

      <div className="flex flex-wrap items-center gap-3">
        <button
          type="button"
          onClick={addRow}
          disabled={disabled || value.length >= MAX_QUESTIONS}
          className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg border border-outline-variant/30 text-sm font-medium text-on-surface hover:bg-surface-container-low disabled:opacity-50"
        >
          <Plus className="w-4 h-4" />
          Add question
        </button>
        <p className="text-xs text-on-surface-variant">
          {filledCount === 0
            ? "No questions yet"
            : `${filledCount} question${filledCount === 1 ? "" : "s"} ready`}
          {filledCount >= MAX_QUESTIONS && (
            <span className="text-amber-600 dark:text-amber-400 ml-1">(max {MAX_QUESTIONS})</span>
          )}
        </p>
      </div>
    </div>
  );
}
