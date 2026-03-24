import { useState, useEffect } from "react";
import { useGenerate, useExtractJd, useUpdateApplication, useApplication } from "@/hooks/useApplications";
import { useProfile } from "@/hooks/useProfile";
import { Link } from "react-router-dom";
import { useGenerationStore } from "@/stores/generationStore";
import ConfirmationModal from "@/components/common/ConfirmationModal";

type GenerationMode = "conservative" | "balanced" | "aggressive";

const MODE_LABELS: Record<GenerationMode, { label: string; desc: string }> = {
  conservative: { label: "Conservative", desc: "Minimal rewriting — keeps original wording" },
  balanced: { label: "Balanced", desc: "Default — matches JD tone while preserving facts" },
  aggressive: { label: "Aggressive", desc: "Maximises keyword alignment and JD phrasing" },
};

interface Props {
  appId: string;
  initialJd?: string | null;
  initialCompanyProfile?: string | null;
  initialDynamicPrompt?: string | null;
  initialGenerationMode?: GenerationMode | null;
  hasExistingVersion?: boolean;
  onGenerateSuccess?: (versionId: string) => void;
  disabled?: boolean;
}

export default function JDInput({
  appId,
  initialJd = "",
  initialCompanyProfile = "",
  initialDynamicPrompt = "",
  initialGenerationMode = "balanced",
  hasExistingVersion = false,
  onGenerateSuccess,
  disabled = false,
}: Props) {
  const [jdText, setJdText] = useState(initialJd || "");
  const [companyProfile, setCompanyProfile] = useState(initialCompanyProfile || "");
  const [dynamicPrompt, setDynamicPrompt] = useState(initialDynamicPrompt || "");
  const [generationMode, setGenerationMode] = useState<GenerationMode>(initialGenerationMode || "balanced");

  useEffect(() => {
    if (initialJd) setJdText(initialJd);
    if (initialCompanyProfile) setCompanyProfile(initialCompanyProfile);
    if (initialDynamicPrompt) setDynamicPrompt(initialDynamicPrompt);
    if (initialGenerationMode) setGenerationMode(initialGenerationMode);
  }, [initialJd, initialCompanyProfile, initialDynamicPrompt, initialGenerationMode]);
  const updateApp = useUpdateApplication();
  const generate = useGenerate(appId);
  const extractJd = useExtractJd(appId);
  const isGenerating = useGenerationStore((s) => s.isGenerating(appId));
  const canStartMore = useGenerationStore((s) => s.canStartMore());
  const canGenerate = isGenerating || canStartMore;
  const [regenerateConfirmOpen, setRegenerateConfirmOpen] = useState(false);
  const { data: app } = useApplication(appId);
  const { data: profile } = useProfile();
  const comparisonOn = app?.use_baseline_comparison ?? false;
  const profileHasBaselineFile = !!(profile?.baseline_original_filename);

  const doGenerate = async () => {
    if (!jdText.trim()) return;
    const result = await generate.mutateAsync({
      jd_text: jdText.trim(),
      dynamic_prompt: dynamicPrompt || null,
      company_profile: companyProfile.trim() || null,
    });
    onGenerateSuccess?.(result.version_id);
    setRegenerateConfirmOpen(false);
  };

  const handleGenerate = () => {
    if (hasExistingVersion) {
      setRegenerateConfirmOpen(true);
    } else {
      void doGenerate();
    }
  };

  const wordCount = jdText.trim().split(/\s+/).filter(Boolean).length;
  const warnShort = wordCount > 0 && wordCount < 50;
  const lastGeneratedJd = (initialJd || "").trim();
  const isModifiedSinceGeneration =
    hasExistingVersion && lastGeneratedJd.length > 0 && jdText.trim() !== lastGeneratedJd;
  const dynamicPromptFilled = (dynamicPrompt || "").trim().length > 0;

  const handleSaveDraft = async () => {
    await updateApp.mutateAsync({
      id: appId,
      data: {
        jd_text: jdText.trim() || null,
        dynamic_prompt: dynamicPrompt.trim() || null,
        company_profile: companyProfile.trim() || null,
      },
    });
  };

  const textareaClass = `w-full bg-surface-container-lowest border-none rounded-xl px-4 py-3 text-sm resize-none ${disabled ? "opacity-90 cursor-not-allowed" : ""}`;

  return (
    <div className="space-y-4">
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Left: Job Description */}
        <div className="flex flex-col min-w-0">
          <h3 className="text-[10px] font-bold text-outline uppercase tracking-wider mb-1">
            Job Description
          </h3>
          <textarea
            value={jdText}
            onChange={(e) => setJdText(e.target.value)}
            placeholder="Paste the full job description here..."
            rows={12}
            readOnly={disabled}
            className={`${textareaClass} flex-1 min-h-[200px]`}
          />
          <p className="mt-1 text-[10px] font-mono text-outline">
            {wordCount} words
          </p>
          {warnShort && (
            <div className="mt-2 p-3 bg-amber-50 border-l-4 border-amber-500 rounded-r-xl text-sm text-amber-800">
              This JD may not contain enough detail for effective tailoring. Consider pasting the full posting.
            </div>
          )}
        </div>

        {/* Right: Company Profile & Dynamic Prompt */}
        <div className="flex flex-col gap-4 min-w-0">
          <div>
            <h3 className="text-[10px] font-bold text-outline uppercase tracking-wider mb-1">
              Company Profile <span className="font-normal text-outline">(optional)</span>
            </h3>
            <p className="text-[11px] text-outline mb-2">
              Brief context about the company (culture, products, mission) helps align tone and terminology.
            </p>
            <textarea
              value={companyProfile}
              onChange={(e) => setCompanyProfile(e.target.value)}
              placeholder="e.g. Series B fintech, remote-first, B2B SaaS..."
              rows={5}
              readOnly={disabled}
              className={textareaClass}
            />
          </div>
          <details className="group" open={dynamicPromptFilled}>
            <summary className="cursor-pointer text-sm font-medium text-on-surface-variant hover:text-on-surface">
              Dynamic Prompt (optional)
            </summary>
            <p className="mt-1 text-[11px] text-outline">
              Extra instructions for this application only — e.g. emphasize leadership, avoid certain terms.
            </p>
            <textarea
              value={dynamicPrompt}
              onChange={(e) => setDynamicPrompt(e.target.value)}
              placeholder="e.g. Emphasize my experience with AI/ML products; avoid mentioning contract work."
              rows={3}
              readOnly={disabled}
              className={`mt-2 ${textareaClass}`}
            />
          </details>

          <div>
            <h3 className="text-[10px] font-bold text-outline uppercase tracking-wider mb-1.5">
              Generation mode
            </h3>
            <div className="flex gap-1.5">
              {(Object.keys(MODE_LABELS) as GenerationMode[]).map((mode) => (
                <button
                  key={mode}
                  type="button"
                  onClick={() => setGenerationMode(mode)}
                  disabled={disabled}
                  className={`flex-1 px-2.5 py-2 rounded-lg text-xs font-medium border transition-colors ${
                    generationMode === mode
                      ? "bg-primary/10 border-primary/40 text-primary"
                      : "bg-surface-container-lowest border-outline-variant/20 text-on-surface-variant hover:border-outline-variant/40"
                  } ${disabled ? "opacity-70 cursor-not-allowed" : ""}`}
                  title={MODE_LABELS[mode].desc}
                >
                  {MODE_LABELS[mode].label}
                </button>
              ))}
            </div>
            <p className="mt-1 text-[10px] text-outline">
              {MODE_LABELS[generationMode].desc}
            </p>
          </div>

          <div>
            <label className="flex items-center gap-2 cursor-pointer">
              <input
                type="checkbox"
                checked={comparisonOn}
                onChange={(e) => {
                  void updateApp.mutateAsync({
                    id: appId,
                    data: { use_baseline_comparison: e.target.checked },
                  });
                }}
                disabled={disabled || updateApp.isPending}
                className="rounded border-outline-variant/40 text-primary focus:ring-primary/30"
              />
              <span className="text-[10px] font-bold text-outline uppercase tracking-wider">
                Use existing resume as reference
              </span>
            </label>
            {comparisonOn && (
              <div className="mt-2 space-y-1.5">
                <p className="text-[11px] text-outline">
                  Your uploaded resume will be used as context during generation to produce a better-tailored result.
                  After generating, both resumes will be automatically analyzed and compared so you can decide which
                  one to use. Upload in{" "}
                  <Link to="/settings/profile" className="text-primary font-medium hover:underline">
                    Settings → Profile
                  </Link>
                  .
                </p>
                {!profileHasBaselineFile && (
                  <p className="text-[11px] text-amber-700 bg-amber-50 border border-amber-200/80 rounded-lg px-2 py-1.5">
                    Upload your current resume in Settings → Profile to enable comparison.
                  </p>
                )}
              </div>
            )}
          </div>
        </div>
      </div>

      {isModifiedSinceGeneration && (
        <p className="text-[11px] font-medium text-amber-600">
          Modified since last generation — save draft, then click Generate in the recommendations header.
        </p>
      )}
      <div className="flex flex-wrap gap-2">
        <button
          type="button"
          onClick={handleSaveDraft}
          disabled={disabled || updateApp.isPending}
          className="py-2.5 px-6 bg-surface-container-high hover:bg-surface-container-highest rounded-xl font-medium disabled:opacity-50"
        >
          {updateApp.isPending ? "Saving…" : "Save draft"}
        </button>
        <button
          type="button"
          onClick={() => void extractJd.mutateAsync(jdText.trim())}
          disabled={disabled || !jdText.trim() || extractJd.isPending}
          className="py-2.5 px-4 bg-surface-container rounded-xl font-medium text-sm border border-outline-variant/30 disabled:opacity-50"
          title="Extract JD requirements only (optional). Generate still works without this step."
        >
          {extractJd.isPending ? "Extracting…" : "Extract JD"}
        </button>
        <button
          type="button"
          onClick={handleGenerate}
          disabled={disabled || !jdText.trim() || generate.isPending || !canGenerate}
          className="flex-1 py-3 bg-gradient-to-br from-primary to-primary-container text-white rounded-xl font-semibold shadow-cta disabled:opacity-50"
        >
          {generate.isPending
            ? "Processing"
            : !canGenerate && !isGenerating
              ? "5 generations in progress — wait"
              : hasExistingVersion
                ? "Regenerate"
                : "Generate"}
        </button>
      </div>
      {regenerateConfirmOpen && (
        <ConfirmationModal
          title="Regenerate recommendations"
          message="This will create a new version. Your current recommendations will remain in version history. Continue?"
          confirmLabel="Regenerate"
          cancelLabel="Cancel"
          onConfirm={() => void doGenerate()}
          onCancel={() => setRegenerateConfirmOpen(false)}
          isLoading={generate.isPending}
        />
      )}
    </div>
  );
}
