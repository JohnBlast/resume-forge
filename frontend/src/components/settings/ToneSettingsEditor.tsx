import { useEffect, useState } from "react";
import toast from "react-hot-toast";
import { Loader2, ChevronDown, ChevronUp } from "lucide-react";
import { useProfile, useUpdateProfile } from "@/hooks/useProfile";
import { qaGeneratorApi } from "@/api/qaGenerator";
import { PageLoadingSkeleton } from "@/components/common/Skeleton";
import type { UserProfileUpdate } from "@/types";

const PRESETS = ["concise", "balanced", "detailed", "informal", "formal"] as const;

const GUIDED_SCENARIOS = [
  {
    id: "project_win",
    title: "A project you're proud of",
    prompt:
      "Think of a project or achievement from work that you're genuinely proud of. In your own words, describe what happened — what was the situation, what did you do, and how did it turn out? Write it the way you'd tell a friend or colleague, not how you'd put it on a resume.",
    placeholder:
      "e.g. So at my last company we had this problem where clients kept asking for custom reports and it was eating up engineering time. I pitched building a self-serve reporting tool and got my manager on board. Took about 3 months to ship but once we did, report requests dropped by like 60%. Pretty satisfying honestly.",
  },
  {
    id: "tough_situation",
    title: "A tough situation at work",
    prompt:
      "Describe a time things went wrong at work or you faced a real challenge. What happened, how did you handle it, and what was the result? Write it naturally — the way you'd explain it to someone over coffee.",
    placeholder:
      "e.g. We had a major client threaten to leave because our platform kept having performance issues during market hours. I had to step in and basically become the single point of contact, coordinate between three teams, and push for a fix in two weeks. We pulled it off but it was stressful.",
  },
  {
    id: "explain_work",
    title: "Explain what you do",
    prompt:
      "Imagine someone at a dinner party asks \"so what do you actually do at work?\" Write your answer the way you'd naturally say it — not a job description, but how you'd really explain it.",
    placeholder:
      "e.g. I'm a product manager at a fintech company. Basically I figure out what we should build next by talking to customers and looking at data, then I work with engineers and designers to make it happen. Most of my time is spent in meetings and writing specs but I also do a lot of stakeholder management.",
  },
] as const;

export default function ToneSettingsEditor() {
  const { data: profile, isLoading } = useProfile();
  const update = useUpdateProfile();

  const [toneSource, setToneSource] = useState<"writing_sample" | "preset">("preset");
  const [writingSample, setWritingSample] = useState("");
  const [tonePreset, setTonePreset] = useState<(typeof PRESETS)[number]>("balanced");
  const [analyzing, setAnalyzing] = useState(false);
  const [inputMode, setInputMode] = useState<"guided" | "freeform">("guided");
  const [selectedScenario, setSelectedScenario] = useState(0);
  const [guidedExpanded, setGuidedExpanded] = useState(true);

  useEffect(() => {
    if (!profile) return;
    setToneSource(profile.qa_tone_source ?? "preset");
    setWritingSample(profile.qa_writing_sample ?? "");
    const p = profile.qa_tone_preset;
    if (p && PRESETS.includes(p as (typeof PRESETS)[number])) {
      setTonePreset(p as (typeof PRESETS)[number]);
    }
  }, [profile]);

  if (isLoading || !profile) {
    return <PageLoadingSkeleton />;
  }

  const short = writingSample.trim().length > 0 && writingSample.trim().length < 50;
  const canSaveWriting =
    toneSource === "preset" || (toneSource === "writing_sample" && writingSample.trim().length >= 50);

  const buildPayload = (toneProfile?: Record<string, unknown> | null): UserProfileUpdate => {
    const base: UserProfileUpdate = {
      qa_tone_source: toneSource,
      qa_tone_preset: toneSource === "preset" ? tonePreset : null,
      qa_writing_sample: toneSource === "writing_sample" ? writingSample.trim() : null,
    };
    if (toneProfile !== undefined) {
      base.qa_tone_profile = toneProfile;
    } else if (toneSource === "preset") {
      base.qa_tone_profile = null;
    }
    return base;
  };

  const handleSave = () => {
    if (!canSaveWriting) {
      toast.error("Writing sample must be at least 50 characters when using your own writing.");
      return;
    }
    update.mutate(buildPayload());
  };

  const handleAnalyze = async () => {
    const ws = writingSample.trim();
    if (ws.length < 50) {
      toast.error("Paste at least 50 characters to analyze tone.");
      return;
    }
    setAnalyzing(true);
    try {
      const { tone_profile } = await qaGeneratorApi.extractTone(ws);
      update.mutate(
        {
          qa_tone_source: "writing_sample",
          qa_writing_sample: ws,
          qa_tone_profile: tone_profile as unknown as Record<string, unknown>,
        },
        {
          onSuccess: () => {
            setToneSource("writing_sample");
          },
        }
      );
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "Analyze failed");
    } finally {
      setAnalyzing(false);
    }
  };

  const scenario = GUIDED_SCENARIOS[selectedScenario];

  return (
    <div className="space-y-6 max-w-2xl">
      <div>
        <h2 className="font-headline text-xl font-bold text-on-surface">Q&amp;A tone</h2>
        <p className="text-sm text-on-surface-variant mt-1">
          Used for all application Q&amp;A answers. Match your natural voice with a short writing
          exercise, or pick a preset.
        </p>
      </div>

      <div className="flex flex-wrap gap-4 text-sm">
        <label className="inline-flex items-center gap-2 cursor-pointer">
          <input
            type="radio"
            name="qa-tone-mode"
            checked={toneSource === "preset"}
            onChange={() => setToneSource("preset")}
          />
          Use a preset
        </label>
        <label className="inline-flex items-center gap-2 cursor-pointer">
          <input
            type="radio"
            name="qa-tone-mode"
            checked={toneSource === "writing_sample"}
            onChange={() => setToneSource("writing_sample")}
          />
          Use my writing style
        </label>
      </div>

      {toneSource === "writing_sample" && (
        <div className="rounded-2xl border border-outline-variant/20 bg-surface-container-low/50 p-4 space-y-4">
          {/* Mode toggle */}
          <div className="flex gap-2">
            <button
              type="button"
              onClick={() => setInputMode("guided")}
              className={`px-3 py-1.5 rounded-lg text-sm font-medium transition-colors ${
                inputMode === "guided"
                  ? "bg-primary/10 text-primary border border-primary/30"
                  : "bg-surface-container text-on-surface-variant border border-outline-variant/20 hover:bg-surface-container-high"
              }`}
            >
              Guided prompt
            </button>
            <button
              type="button"
              onClick={() => setInputMode("freeform")}
              className={`px-3 py-1.5 rounded-lg text-sm font-medium transition-colors ${
                inputMode === "freeform"
                  ? "bg-primary/10 text-primary border border-primary/30"
                  : "bg-surface-container text-on-surface-variant border border-outline-variant/20 hover:bg-surface-container-high"
              }`}
            >
              Paste my own text
            </button>
          </div>

          {inputMode === "guided" ? (
            <div className="space-y-3">
              {/* Scenario description */}
              <div
                className="cursor-pointer select-none"
                onClick={() => setGuidedExpanded(!guidedExpanded)}
              >
                <div className="flex items-start gap-2">
                  <div className="flex-1">
                    <p className="text-sm font-medium text-on-surface">
                      Write a short response to a scenario
                    </p>
                    <p className="text-xs text-on-surface-variant mt-0.5">
                      This captures your natural voice better than pasting old text. Write how you'd
                      naturally say it — don't try to sound polished.
                    </p>
                  </div>
                  {guidedExpanded ? (
                    <ChevronUp className="w-4 h-4 text-on-surface-variant mt-1 flex-shrink-0" />
                  ) : (
                    <ChevronDown className="w-4 h-4 text-on-surface-variant mt-1 flex-shrink-0" />
                  )}
                </div>
              </div>

              {guidedExpanded && (
                <>
                  {/* Scenario selector tabs */}
                  <div className="flex gap-2">
                    {GUIDED_SCENARIOS.map((s, i) => (
                      <button
                        key={s.id}
                        type="button"
                        onClick={() => setSelectedScenario(i)}
                        className={`px-3 py-1.5 rounded-lg text-xs font-medium transition-colors ${
                          selectedScenario === i
                            ? "bg-secondary-container text-on-secondary-container"
                            : "bg-surface-container text-on-surface-variant hover:bg-surface-container-high"
                        }`}
                      >
                        {s.title}
                      </button>
                    ))}
                  </div>

                  {/* Scenario prompt */}
                  <div className="rounded-xl bg-surface-container p-3 border border-outline-variant/10">
                    <p className="text-sm text-on-surface leading-relaxed">{scenario.prompt}</p>
                  </div>
                </>
              )}

              {/* Writing area */}
              <div>
                <textarea
                  className="w-full min-h-[160px] rounded-xl border border-outline-variant/30 bg-surface px-3 py-2 text-sm leading-relaxed"
                  placeholder={scenario.placeholder}
                  value={writingSample}
                  onChange={(e) => setWritingSample(e.target.value)}
                  maxLength={2000}
                />
                <div className="flex justify-between text-xs text-on-surface-variant mt-1">
                  <span>{writingSample.length}/2000</span>
                  {short && (
                    <span className="text-amber-600 dark:text-amber-400">
                      Write at least a few sentences so we can capture your voice.
                    </span>
                  )}
                </div>
              </div>

              <p className="text-xs text-on-surface-variant/70 italic">
                Tip: Don't overthink it. The messier and more natural your writing, the better we
                can match your real voice. Typos and casual language are fine.
              </p>
            </div>
          ) : (
            /* Freeform paste mode (original) */
            <div className="space-y-3">
              <label className="block text-sm font-medium text-on-surface">Writing sample</label>
              <textarea
                className="w-full min-h-[120px] rounded-xl border border-outline-variant/30 bg-surface px-3 py-2 text-sm"
                placeholder="Paste 3-5 sentences from an email, Slack message, or anything you wrote naturally."
                value={writingSample}
                onChange={(e) => setWritingSample(e.target.value)}
                maxLength={2000}
              />
              <div className="flex justify-between text-xs text-on-surface-variant">
                <span>{writingSample.length}/2000</span>
                {short && (
                  <span className="text-amber-600 dark:text-amber-400">
                    At least 50 characters required for tone matching.
                  </span>
                )}
              </div>
            </div>
          )}

          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              disabled={analyzing || writingSample.trim().length < 50}
              onClick={handleAnalyze}
              className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-primary text-on-primary text-sm font-medium disabled:opacity-50"
            >
              {analyzing ? <Loader2 className="w-4 h-4 animate-spin" /> : null}
              Analyze &amp; save tone
            </button>
          </div>
        </div>
      )}

      {toneSource === "preset" && (
        <div className="space-y-2">
          <p className="text-sm font-medium text-on-surface">Preset</p>
          <div className="flex flex-wrap gap-3">
            {PRESETS.map((p) => (
              <label key={p} className="inline-flex items-center gap-1.5 text-sm cursor-pointer">
                <input
                  type="radio"
                  name="qa-tone-preset"
                  checked={tonePreset === p}
                  onChange={() => {
                    setToneSource("preset");
                    setTonePreset(p);
                  }}
                />
                <span className="capitalize">{p}</span>
              </label>
            ))}
          </div>
        </div>
      )}

      <button
        type="button"
        onClick={handleSave}
        disabled={update.isPending || !canSaveWriting}
        className="px-5 py-2.5 rounded-xl font-semibold text-sm bg-primary text-on-primary disabled:opacity-50"
      >
        {update.isPending ? "Saving..." : "Save"}
      </button>

      {profile.qa_tone_profile && toneSource === "writing_sample" && (
        <p className="text-xs text-on-surface-variant">
          A tone profile is saved from your last analysis. Use &quot;Analyze &amp; save tone&quot;
          to refresh it after editing the sample.
        </p>
      )}
    </div>
  );
}
