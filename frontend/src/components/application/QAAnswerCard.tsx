import { useCallback, useEffect, useMemo, useRef } from "react";
import { useEditor, EditorContent } from "@tiptap/react";
import StarterKit from "@tiptap/starter-kit";
import Placeholder from "@tiptap/extension-placeholder";
import { Copy, RefreshCw, ChevronDown } from "lucide-react";
import toast from "react-hot-toast";
import type { QAQuestionResult } from "@/types";
import { cn } from "@/utils/cn";

function toEditorHtml(text: string): string {
  if (!text) return "<p></p>";
  if (text.trimStart().startsWith("<")) return text;
  let t = text
    .replace(/\*\*(.+?)\*\*/g, "$1")
    .replace(/\*(.+?)\*/g, "$1")
    .replace(/__(.+?)__/g, "$1")
    .replace(/_(.+?)_/g, "$1");
  const esc = t
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;");
  return `<p>${esc.replace(/\n\n/g, "</p><p>").replace(/\n/g, "<br/>")}</p>`;
}

function confidenceLevel(c: number): "high" | "medium" | "low" {
  if (c >= 0.7) return "high";
  if (c >= 0.4) return "medium";
  return "low";
}

type Props = {
  result: QAQuestionResult;
  onRegenerate: () => void;
  onPatch: (resultId: string, body: { answer_text?: string; was_edited?: boolean; was_copied?: boolean }) => void;
  regeneratePending?: boolean;
  toneMenu?: React.ReactNode;
};

export default function QAAnswerCard({
  result,
  onRegenerate,
  onPatch,
  regeneratePending,
  toneMenu,
}: Props) {
  const patchTimer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const level = confidenceLevel(result.confidence);
  const dots = useMemo(() => {
    const n = level === "high" ? 3 : level === "medium" ? 2 : 1;
    return [0, 1, 2].map((i) => (
      <span
        key={i}
        className={cn(
          "inline-block w-2 h-2 rounded-full",
          i < n ? "bg-primary" : "bg-outline-variant/40"
        )}
      />
    ));
  }, [level]);

  const editor = useEditor({
    extensions: [
      StarterKit,
      Placeholder.configure({ placeholder: "Edit your answer…" }),
    ],
    content: toEditorHtml(result.answer_text),
    editorProps: {
      attributes: {
        class:
          "prose prose-sm dark:prose-invert max-w-none min-h-[120px] focus:outline-none px-1 py-2",
      },
    },
    onUpdate: ({ editor: ed }) => {
      if (patchTimer.current) clearTimeout(patchTimer.current);
      patchTimer.current = setTimeout(() => {
        onPatch(result.result_id, { answer_text: ed.getHTML(), was_edited: true });
      }, 800);
    },
  });

  useEffect(() => {
    if (!editor) return;
    const html = toEditorHtml(result.answer_text);
    if (html !== editor.getHTML()) {
      editor.commands.setContent(html, { emitUpdate: false });
    }
  }, [editor, result.result_id, result.answer_text]);

  const copyPlain = useCallback(() => {
    const text = editor?.getText({ blockSeparator: "\n" }) ?? result.answer_text.replace(/<[^>]+>/g, "");
    navigator.clipboard.writeText(text).then(() => {
      toast.success("Copied");
      onPatch(result.result_id, { was_copied: true });
    });
  }, [editor, onPatch, result.answer_text, result.result_id]);

  const lowConf = result.confidence < 0.3;
  const noExp =
    result.warnings?.some((w) => /no direct experience/i.test(w)) ||
    (result.answer_strategy === "gap_reframe" && result.evidence_bullets.length === 0);

  return (
    <div className="rounded-2xl border border-outline-variant/25 bg-surface-container-low/40 p-4 space-y-3">
      <div className="space-y-1">
        <p className="text-xs font-medium text-on-surface-variant uppercase tracking-wide">Question</p>
        <p className="text-sm font-medium text-on-surface">{result.question_text}</p>
      </div>
      <div className="flex flex-wrap items-center gap-2 text-xs">
        <span className="px-2 py-0.5 rounded-md bg-surface-container-high/80 capitalize">
          {result.question_type.replace(/_/g, " ")}
        </span>
        <span className="px-2 py-0.5 rounded-md bg-surface-container-high/80 capitalize">
          {result.answer_strategy.replace(/_/g, " ")}
        </span>
        <span className="inline-flex items-center gap-1" title="Confidence">
          {dots}
        </span>
        {result.gap_acknowledged && (
          <span className="px-2.5 py-1 rounded-lg text-xs font-medium bg-amber-400 text-amber-950 dark:bg-amber-600 dark:text-amber-50 border border-amber-500/30 dark:border-amber-500/40">
            Gap addressed — review carefully
          </span>
        )}
        {lowConf && (
          <span className="px-2.5 py-1 rounded-lg text-xs font-medium bg-amber-300/80 text-amber-950 dark:bg-amber-700/90 dark:text-amber-50 border border-amber-500/30 dark:border-amber-500/40">
            Low confidence — review and edit recommended
          </span>
        )}
      </div>

      {noExp && (
        <p className="text-xs text-amber-800 dark:text-amber-200 bg-amber-500/10 rounded-lg px-3 py-2">
          We couldn&apos;t find relevant experience for this question. The answer acknowledges this gap —
          you may want to skip this question or provide additional context.
        </p>
      )}

      <EditorContent editor={editor} className="rounded-xl border border-outline-variant/20 bg-surface px-2" />

      <details className="text-sm">
        <summary className="cursor-pointer text-on-surface-variant font-medium">Based on</summary>
        <ul className="mt-2 space-y-1 list-disc list-inside text-on-surface-variant">
          {(result.evidence_bullets || []).map((e) => (
            <li key={e.bullet_id}>
              <span className="text-on-surface/90">{e.bullet_text}</span>{" "}
              <span className="text-xs opacity-70">({e.relevance})</span>
            </li>
          ))}
          {(!result.evidence_bullets || result.evidence_bullets.length === 0) && (
            <li className="list-none text-xs">No bank bullets cited</li>
          )}
        </ul>
      </details>

      <div className="flex flex-wrap gap-2 pt-1">
        <button
          type="button"
          onClick={copyPlain}
          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-outline-variant/30 text-sm hover:bg-surface-container-low"
        >
          <Copy className="w-4 h-4" />
          Copy
        </button>
        <button
          type="button"
          onClick={onRegenerate}
          disabled={regeneratePending}
          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-outline-variant/30 text-sm hover:bg-surface-container-low disabled:opacity-50"
        >
          <RefreshCw className={cn("w-4 h-4", regeneratePending && "animate-spin")} />
          Regenerate
        </button>
        <details className="relative">
          <summary className="list-none cursor-pointer inline-flex items-center gap-1 px-3 py-1.5 rounded-lg border border-outline-variant/30 text-sm hover:bg-surface-container-low">
            Edit tone <ChevronDown className="w-4 h-4" />
          </summary>
          <div className="absolute z-10 mt-1 right-0 min-w-[220px] rounded-xl border border-outline-variant/30 bg-surface p-3 shadow-lg">
            {toneMenu}
          </div>
        </details>
      </div>
    </div>
  );
}
