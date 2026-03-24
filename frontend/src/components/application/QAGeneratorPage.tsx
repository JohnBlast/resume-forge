import { useOutletContext } from "react-router-dom";
import { useEffect, useMemo, useState } from "react";
import { Loader2, Trash2 } from "lucide-react";
import type { ApplicationWorkspaceOutletContext } from "./workspaceOutletContext";
import { useApplicationVersion } from "@/hooks/useApplications";
import {
  clearQAPending,
  readQAPending,
  useQAGenerate,
  useQAClearSession,
  useQAPatchResult,
  useQARegenerate,
  useQASession,
  useQAPendingPoll,
  QA_DRAFT_KEY,
} from "@/hooks/useQAGenerator";
import { bulletBankApi } from "@/api/bulletBank";
import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import QAQuestionInput, { normalizeQuestionsForApi } from "./QAQuestionInput";
import QAAnswerCard from "./QAAnswerCard";
import ConfirmationModal from "@/components/common/ConfirmationModal";
import { cn } from "@/utils/cn";

export default function QAGeneratorPage() {
  const { app, currentVersionId } = useOutletContext<ApplicationWorkspaceOutletContext>();
  const versionId = currentVersionId;
  const versionIdForApi = versionId ?? "";
  const appId = app.application_id;
  const { data: version } = useApplicationVersion(app.application_id, versionId ?? undefined, !!versionId);
  const hrDone = version?.hr_report != null;

  const [questionRows, setQuestionRows] = useState<string[]>([""]);
  const [draftLoaded, setDraftLoaded] = useState(false);
  const [maxWords, setMaxWords] = useState<number | "">("");

  const { data: bullets = [] } = useQuery({
    queryKey: ["bullet-bank"],
    queryFn: () => bulletBankApi.list(),
  });
  const bankEmpty = bullets.length === 0;

  const qaSession = useQASession(app.application_id, versionId ?? undefined, !!versionId && hrDone);
  const generate = useQAGenerate(app.application_id, versionIdForApi);
  const regenerate = useQARegenerate(app.application_id, versionIdForApi);
  const patch = useQAPatchResult(app.application_id, versionIdForApi);
  const clearSession = useQAClearSession(app.application_id, versionIdForApi);
  const [clearConfirmOpen, setClearConfirmOpen] = useState(false);

  const parsedQs = useMemo(() => normalizeQuestionsForApi(questionRows), [questionRows]);

  const qaStoragePending = useQAPendingPoll(appId);
  const pendingPayload = readQAPending(appId);
  const pendingForThisVersion =
    !!versionId && !!pendingPayload && pendingPayload.versionId === versionId;
  const locked =
    generate.isPending ||
    regenerate.isPending ||
    (qaStoragePending && pendingForThisVersion);

  useEffect(() => {
    if (!versionId) return;
    setDraftLoaded(false);
    try {
      const raw = sessionStorage.getItem(QA_DRAFT_KEY(appId, versionId));
      if (!raw) {
        setQuestionRows([""]);
      } else {
        const parsed = JSON.parse(raw) as unknown;
        if (Array.isArray(parsed) && parsed.every((x) => typeof x === "string")) {
          setQuestionRows(parsed.length ? parsed : [""]);
        } else {
          setQuestionRows([""]);
        }
      }
    } catch {
      setQuestionRows([""]);
    }
    setDraftLoaded(true);
  }, [appId, versionId]);

  useEffect(() => {
    if (!versionId || !draftLoaded) return;
    sessionStorage.setItem(QA_DRAFT_KEY(appId, versionId), JSON.stringify(questionRows));
  }, [appId, versionId, questionRows, draftLoaded]);

  useEffect(() => {
    const data = qaSession.data;
    if (data?.questions?.length && readQAPending(appId)) {
      clearQAPending(appId);
    }
  }, [qaSession.data, appId]);

  const canGenerate = hrDone && !!versionId && parsedQs.length > 0 && !bankEmpty;

  const handleGenerate = () => {
    if (!versionId) return;
    generate.mutate({
      questions: parsedQs,
      max_words: typeof maxWords === "number" ? maxWords : undefined,
    });
  };

  if (!versionId) {
    return <p className="text-sm text-on-surface-variant">Select or create a resume version first.</p>;
  }

  if (!hrDone) {
    return (
      <div className="rounded-xl border border-outline-variant/25 bg-surface-container-low/50 p-6 text-center">
        <p className="text-on-surface font-medium">HR review required</p>
        <p className="text-sm text-on-surface-variant mt-2">
          Complete HR Review first to unlock Q&A answers grounded in your fit assessment.
        </p>
      </div>
    );
  }

  if (bankEmpty) {
    return (
      <div className="rounded-xl border border-amber-500/30 bg-amber-500/10 p-6">
        <p className="font-medium text-on-surface">Add bullets to your bullet bank first.</p>
        <Link to="/bullet-bank" className="text-primary text-sm font-medium mt-2 inline-block">
          Go to Bullet Bank
        </Link>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="font-headline text-lg font-bold text-on-surface">Application Q&A</h2>
          <p className="text-sm text-on-surface-variant mt-0.5">
            Grounded answers from your bullet bank and HR review. Tone:{" "}
            <Link to="/settings?tab=qa-tone" className="text-primary font-medium hover:underline">
              Settings → Q&A
            </Link>
          </p>
        </div>
      </div>

      {locked && (
        <div
          className="flex flex-wrap items-center gap-3 px-4 py-3 rounded-xl bg-amber-500/10 border border-amber-500/30 text-sm"
          aria-live="polite"
          aria-busy="true"
        >
          <Loader2 className="w-5 h-5 text-amber-600 dark:text-amber-400 animate-spin shrink-0" />
          <span className="font-semibold text-on-surface">
            {generate.isPending || regenerate.isPending
              ? "Generating Q&A answers…"
              : "Finishing Q&A on the server…"}
          </span>
          <span className="text-on-surface-variant">
            You can switch tabs; come back to see results.
          </span>
        </div>
      )}

      <div className="flex flex-col lg:flex-row gap-6 w-full max-w-[1600px]">
        {/* Left: Questions */}
        <div className="lg:w-[380px] lg:shrink-0 space-y-4">
          <div className="rounded-xl border border-outline-variant/20 bg-surface-container-low/30 p-4">
            <QAQuestionInput
              value={questionRows}
              onChange={setQuestionRows}
              disabled={locked}
            />
            <div className="flex flex-wrap items-center gap-3 mt-4 pt-4 border-t border-outline-variant/20">
              <label className="flex items-center gap-2 text-sm">
                <span className="text-on-surface-variant">Max words per answer</span>
                <input
                  type="number"
                  min={50}
                  max={800}
                  step={50}
                  placeholder="No limit"
                  value={maxWords === "" ? "" : maxWords}
                  onChange={(e) => {
                    const v = e.target.value;
                    if (v === "") {
                      setMaxWords("");
                      return;
                    }
                    const n = parseInt(v, 10);
                    if (!Number.isNaN(n)) setMaxWords(Math.min(800, Math.max(50, n)));
                  }}
                  disabled={locked}
                  className="w-20 rounded-lg border border-outline-variant/30 bg-surface px-2 py-1.5 text-sm"
                />
              </label>
              <button
                type="button"
                onClick={handleGenerate}
                disabled={!canGenerate || locked}
                className={cn(
                  "px-5 py-2.5 rounded-xl font-semibold text-sm bg-primary text-on-primary",
                  "disabled:opacity-50 disabled:cursor-not-allowed"
                )}
              >
                {generate.isPending ? (
                  <span className="inline-flex items-center gap-2">
                    <Loader2 className="w-4 h-4 animate-spin" />
                    Generating…
                  </span>
                ) : (
                  "Generate answers"
                )}
              </button>
            </div>
          </div>

          {generate.isError && (
            <div className="rounded-xl border border-red-500/40 bg-red-500/10 px-4 py-3 text-sm text-red-900 dark:text-red-100">
              {(generate.error as Error)?.message || "Generation failed"}
              <button
                type="button"
                className="ml-3 underline font-medium"
                onClick={() => generate.reset()}
              >
                Dismiss
              </button>
            </div>
          )}
        </div>

        {/* Right: Answers */}
        <div className="flex-1 min-w-0">
          {qaSession.data && qaSession.data.questions.length > 0 && (
            <div className="flex justify-end mb-3">
              <button
                type="button"
                onClick={() => setClearConfirmOpen(true)}
                disabled={locked}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-outline-variant/30 text-sm text-on-surface-variant hover:bg-rose-500/10 hover:text-rose-600 dark:hover:text-rose-400 hover:border-rose-500/30 disabled:opacity-50"
              >
                <Trash2 className="w-4 h-4" />
                Clear Q&A
              </button>
            </div>
          )}
          {clearConfirmOpen && (
            <ConfirmationModal
              title="Clear Q&A"
              message="This will remove all generated answers for this version. Your question drafts will be kept. Continue?"
              confirmLabel="Clear"
              cancelLabel="Cancel"
              destructive
              onConfirm={() => {
                clearSession.mutate(undefined, {
                  onSettled: () => setClearConfirmOpen(false),
                });
              }}
              onCancel={() => setClearConfirmOpen(false)}
              isLoading={clearSession.isPending}
            />
          )}
          {qaSession.isLoading && <PageSpinner />}
          {qaSession.isError && (
            <p className="text-sm text-red-600 dark:text-red-400">{(qaSession.error as Error)?.message}</p>
          )}
          {qaSession.data && qaSession.data.questions.length > 0 && (
            <div className="space-y-4">
              {qaSession.data!.questions.map((q) => (
                <QAAnswerCard
                  key={q.result_id}
                  result={q}
                  onRegenerate={() => regenerate.mutate(q.result_id)}
                  onPatch={(id, body) => patch.mutate({ resultId: id, body })}
                  regeneratePending={regenerate.isPending}
                  toneMenu={
                    <p className="text-xs text-on-surface-variant">
                      Change tone in{" "}
                      <Link to="/settings?tab=qa-tone" className="text-primary font-medium">
                        Settings → Q&A
                      </Link>
                      , then regenerate.
                    </p>
                  }
                />
              ))}
            </div>
          )}
          {!qaSession.isLoading && !qaSession.data && !qaSession.isError && (
            <div className="rounded-xl border border-dashed border-outline-variant/40 bg-surface-container-low/20 p-8 text-center">
              <p className="text-sm text-on-surface-variant">
                No saved session yet — generate answers to see results here.
              </p>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

function PageSpinner() {
  return (
    <div className="flex items-center gap-2 text-on-surface-variant py-8">
      <Loader2 className="w-5 h-5 animate-spin" />
      Loading Q&A…
    </div>
  );
}
