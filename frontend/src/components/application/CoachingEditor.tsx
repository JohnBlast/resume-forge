import { useEffect, useMemo, useRef, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { useEditor, EditorContent } from "@tiptap/react";
import StarterKit from "@tiptap/starter-kit";
import Placeholder from "@tiptap/extension-placeholder";
import { ChevronDown, ChevronRight, Copy, History, Lock, Minus, Plus, Save, Sparkles, X, Zap } from "lucide-react";
import toast from "react-hot-toast";
import { applicationsApi } from "@/api";
import { useApplication, useApplicationVersion, useDismissCheckerFlag, useGenerate, useImproveBullet, useSaveVersion } from "@/hooks/useApplications";
import { useProfile } from "@/hooks/useProfile";
import { useGenerationStore } from "@/stores/generationStore";
import { useBulletBank } from "@/hooks/useBulletBank";
import { useCreateBullet } from "@/hooks/useBulletBank";
import { useEditorStore } from "@/stores/editorStore";
import type { SelectedBullet, RelevanceRanking, VersionSummary } from "@/types";
import { dateRangeSortKey, earlyCareersYearLabel } from "@/utils/dateHelpers";
import { bulletTailoringChanged } from "@/utils/bulletTailoring";
import BulletTextDiff from "./BulletTextDiff";
import RichBulletField from "./RichBulletField";
import RichTextDisplay from "./RichTextDisplay";
import BulletOverLimitModal from "./BulletOverLimitModal";
import VersionHistory from "./VersionHistory";
import ConfirmationModal from "@/components/common/ConfirmationModal";
import { normalizeUserRichText, richTextToPlain } from "@/utils/richText";
import Tooltip from "@/components/common/Tooltip";
import {
  companyResumeExportState,
  distinctPositionKeysFromBullets,
  mergeResumeExcludedForCompany,
} from "@/utils/resumeExportRoles";

interface Props {
  appId: string;
  versionId: string | null;
  onSaveSuccess?: (versionId: string) => void;
  onGenerateSuccess?: (versionId: string) => void;
  versions?: VersionSummary[];
  onVersionSelect?: (versionId: string) => void;
  disabled?: boolean;
}

function formatDateRange(b: { date_range_start?: string | null; date_range_end?: string | null }) {
  const s = b.date_range_start || "";
  const e = b.date_range_end || "";
  if (!s && !e) return null;
  return [s, e].filter(Boolean).join(" – ") || null;
}

function relevanceToPercent(score: number | null | undefined): number {
  const v = score ?? 0;
  return Math.min(100, v <= 1 ? v * 100 : v);
}

function parseDateRange(s: string | null | undefined): { start: string | null; end: string | null } {
  const t = (s || "").trim();
  if (!t) return { start: null, end: null };
  for (const sep of ["–", "-", "—", " to "]) {
    if (t.includes(sep)) {
      const [a, b] = t.split(sep, 2);
      return { start: (a || "").trim() || null, end: (b || "").trim() || null };
    }
  }
  return { start: t, end: null };
}

function EditableSkill({
  value,
  onSave,
  disabled = false,
}: {
  value: string;
  onSave: (v: string) => void;
  disabled?: boolean;
}) {
  const [local, setLocal] = useState(value);
  useEffect(() => {
    setLocal(value);
  }, [value]);
  return (
    <li className="flex gap-2 before:content-['\25AA'] before:text-on-surface-variant before:shrink-0">
      <input
        type="text"
        value={local}
        onChange={(e) => setLocal(e.target.value)}
        onBlur={() => {
          const v = local.trim();
          if (v) onSave(v);
        }}
        readOnly={disabled}
        className={`flex-1 min-w-0 bg-transparent border-none py-0.5 px-1 -mx-1 rounded text-inherit ${disabled ? "cursor-not-allowed opacity-90" : "focus:ring-2 focus:ring-primary/20 focus:outline-none focus:bg-surface-container-low/30"}`}
      />
    </li>
  );
}

async function copyText(label: string, text: string) {
  try {
    await navigator.clipboard.writeText(text);
    toast.success(`${label} copied`);
  } catch {
    toast.error("Could not copy");
  }
}

export default function CoachingEditor({
  appId,
  versionId,
  onSaveSuccess,
  onGenerateSuccess,
  versions = [],
  onVersionSelect,
  disabled = false,
}: Props) {
  const qc = useQueryClient();
  const { data: app } = useApplication(appId);
  const { data: version } = useApplicationVersion(appId, versionId ?? undefined);
  const { data: bankBullets = [] } = useBulletBank();
  const { data: profile } = useProfile();
  const generate = useGenerate(appId);
  const isGenerating = useGenerationStore((s) => s.isGenerating(appId));
  const canStartMore = useGenerationStore((s) => s.canStartMore());
  const canGenerate = isGenerating || canStartMore;
  /** Lock all editing while parent shows processing OR this app's generate request is in flight (modal closes immediately). */
  const editingLocked = disabled || generate.isPending;
  const [versionDropdownOpen, setVersionDropdownOpen] = useState(false);
  const [regenerateConfirmOpen, setRegenerateConfirmOpen] = useState(false);
  const {
    summaryText,
    bullets,
    competencies,
    setBullets,
    updateBullet,
    updateCompetency,
    hydrateFromVersion,
  } = useEditorStore();
  const saveVersion = useSaveVersion(appId);
  const createBullet = useCreateBullet();
  const improveBullet = useImproveBullet(appId, versionId ?? "");
  const dismissFlag = useDismissCheckerFlag(appId, versionId ?? "");
  const [collapsedCompanies, setCollapsedCompanies] = useState<Set<string>>(new Set());
  type BulletView = "tailored" | "original" | "diff";
  const [bulletViewMode, setBulletViewMode] = useState<Record<string, BulletView>>({});
  const [overLimitAdd, setOverLimitAdd] = useState<{
    rr: RelevanceRanking & { bullet?: (typeof bankBullets)[0] };
    currentCount: number;
    maxPerRole: number;
  } | null>(null);
  /** "More from your bank": show all unselected bullets by relevance, or filter to one bank company. */
  const [bankMoreCompanyFilter, setBankMoreCompanyFilter] = useState<"all" | string>("all");
  const [resumeSettingsPending, setResumeSettingsPending] = useState(false);
  const lastHydratedVersionIdRef = useRef<string | null>(null);

  const includeEarlyOnResume = app?.include_early_careers !== false;

  const bankById = useMemo(() => new Map(bankBullets.map((b) => [b.bullet_id, b])), [bankBullets]);

  const setCompanyOnResumeExport = async (
    _company: string,
    companyBullets: SelectedBullet[],
    onResume: boolean
  ) => {
    const keys = distinctPositionKeysFromBullets(companyBullets);
    const next = mergeResumeExcludedForCompany(app?.resume_excluded_positions, keys, onResume);
    setResumeSettingsPending(true);
    try {
      await applicationsApi.update(appId, { resume_excluded_positions: next });
      await qc.invalidateQueries({ queryKey: ["applications", appId] });
    } catch {
      toast.error("Could not update resume export");
    } finally {
      setResumeSettingsPending(false);
    }
  };

  const setEarlyCareersOnResumeExport = async (onResume: boolean) => {
    setResumeSettingsPending(true);
    try {
      await applicationsApi.update(appId, { include_early_careers: onResume });
      await qc.invalidateQueries({ queryKey: ["applications", appId] });
    } catch {
      toast.error("Could not update resume export");
    } finally {
      setResumeSettingsPending(false);
    }
  };

  const toggleCompanyCollapsed = (company: string) => {
    setCollapsedCompanies((prev) => {
      const next = new Set(prev);
      if (next.has(company)) next.delete(company);
      else next.add(company);
      return next;
    });
  };

  const setBulletView = (bulletId: string, mode: BulletView) => {
    setBulletViewMode((prev) => ({ ...prev, [bulletId]: mode }));
  };

  useEffect(() => {
    setBulletViewMode({});
  }, [version?.version_id]);

  useEffect(() => {
    setBankMoreCompanyFilter("all");
  }, [appId]);

  useEffect(() => {
    lastHydratedVersionIdRef.current = null;
  }, [versionId]);

  useEffect(() => {
    if (!version) return;
    if (lastHydratedVersionIdRef.current === version.version_id) return;
    lastHydratedVersionIdRef.current = version.version_id;
    hydrateFromVersion(version);
  }, [version, hydrateFromVersion]);

  const editor = useEditor({
    extensions: [
      StarterKit,
      Placeholder.configure({ placeholder: "Suggested professional summary for this role…" }),
    ],
    content: version?.summary_text ?? "",
    onUpdate: ({ editor: ed }) =>
      useEditorStore.getState().setSummaryText(ed.getHTML()),
    editorProps: {
      attributes: {
        class:
          "prose prose-sm max-w-none focus:outline-none min-h-[80px] normal-case [&_*]:normal-case",
      },
    },
  });

  useEffect(() => {
    if (editor && version) {
      const raw = version.summary_text ?? "";
      const html = normalizeUserRichText(raw) || "<p></p>";
      editor.commands.setContent(html);
      useEditorStore.getState().setSummaryText(editor.getHTML(), { sync: true });
    }
  }, [version?.version_id, version?.summary_text, editor]);

  useEffect(() => {
    editor?.setEditable(!editingLocked);
  }, [editor, editingLocked]);

  const {
    groupedByCompany,
    available,
    earlyCareerSectionBullets,
    earlyCareersHeading,
    recommendationsAreEarlyCareerOnly,
  } = useMemo(() => {
    if (!version) {
      return {
        groupedByCompany: [] as { company: string; bullets: SelectedBullet[] }[],
        available: [] as Array<RelevanceRanking & { bullet?: (typeof bankBullets)[0]; isSimilarToSelected?: boolean }>,
        earlyCareerSectionBullets: [] as SelectedBullet[],
        earlyCareersHeading: "Early Careers",
        recommendationsAreEarlyCareerOnly: false,
      };
    }
    const selectedIds = new Set(version.selected_bullets.map((b) => b.source_bullet_id));
    const bulletMap = new Map(bankBullets.map((b) => [b.bullet_id, b]));
    const isEarlySelected = (sb: SelectedBullet) => bulletMap.get(sb.source_bullet_id)?.early_career === true;
    const rankings = version.relevance_rankings ?? [];
    const availableList = rankings
      .filter((r) => !selectedIds.has(r.bullet_id))
      .map((r) => ({ ...r, bullet: bulletMap.get(r.bullet_id) }))
      .filter((r) => r.bullet)
      .map((rr) => {
        const bankText = (rr.bullet?.bullet_text ?? "").toLowerCase();
        const isSimilarToSelected = version.selected_bullets.some((sb) => {
          const selectedText = ((sb.original_text || sb.rewritten_text) ?? "").toLowerCase();
          const wordsA = new Set(
            selectedText.split(/\s+/).filter((w) => w.length > 3)
          );
          const wordsB = new Set(bankText.split(/\s+/).filter((w) => w.length > 3));
          if (wordsA.size === 0 || wordsB.size === 0) return false;
          const intersection = [...wordsA].filter((w) => wordsB.has(w)).length;
          const union = new Set([...wordsA, ...wordsB]).size;
          return union > 0 && intersection / union > 0.5;
        });
        return { ...rr, isSimilarToSelected };
      })
      .sort((a, b) => {
        if (a.isSimilarToSelected !== b.isSimilarToSelected) {
          return a.isSimilarToSelected ? 1 : -1;
        }
        return (b.relevance_score ?? 0) - (a.relevance_score ?? 0);
      });
    const sorted = [...version.selected_bullets].sort(
      (a, b) => (b.relevance_score ?? 0) - (a.relevance_score ?? 0)
    );
    const earlySorted = sorted.filter(isEarlySelected);
    const mainSorted = sorted.filter((b) => !isEarlySelected(b));
    /** When generation only selects early-career bank rows, mainSorted is empty — still show them grouped by company here instead of an empty "Recommended bullets" + lone Early Careers block. */
    const bulletsForCompanyGroups = mainSorted.length > 0 ? mainSorted : earlySorted;
    const byCompany = new Map<string, SelectedBullet[]>();
    for (const b of bulletsForCompanyGroups) {
      const co = b.role_company || "Other";
      if (!byCompany.has(co)) byCompany.set(co, []);
      byCompany.get(co)!.push(b);
    }
    const groupedByCompany = Array.from(byCompany.entries())
      .map(([company, bullets]) => ({
        company,
        bullets: [...bullets].sort(
          (a, b) => dateRangeSortKey(b.date_range) - dateRangeSortKey(a.date_range)
        ),
      }))
      .sort(
        (a, b) =>
          Math.max(...b.bullets.map((x) => dateRangeSortKey(x.date_range)), 0) -
          Math.max(...a.bullets.map((x) => dateRangeSortKey(x.date_range)), 0)
      );
    const earlySortedChrono = [...earlySorted].sort(
      (a, b) => dateRangeSortKey(b.date_range) - dateRangeSortKey(a.date_range)
    );
    const yl = earlyCareersYearLabel(earlySortedChrono.map((x) => x.date_range));
    const earlyCareersHeading = yl ? `Early Careers (${yl})` : "Early Careers";
    /** Separate Early Careers panel only when we also have primary (non–early-career) selections — otherwise those bullets are already shown in Recommended bullets above. */
    const earlyCareerSectionBullets =
      mainSorted.length > 0 && earlySortedChrono.length > 0 ? earlySortedChrono : [];
    const recommendationsAreEarlyCareerOnly =
      mainSorted.length === 0 && earlySortedChrono.length > 0;
    return {
      groupedByCompany,
      available: availableList as Array<RelevanceRanking & { bullet?: (typeof bankBullets)[0]; isSimilarToSelected?: boolean }>,
      earlyCareerSectionBullets,
      earlyCareersHeading,
      recommendationsAreEarlyCareerOnly,
    };
  }, [version, bankBullets]);

  const availableBankCompanies = useMemo(() => {
    const names = new Set<string>();
    for (const rr of available) {
      const c = (rr.bullet?.company ?? "").trim();
      if (c) names.add(c);
    }
    return Array.from(names).sort((a, b) => a.localeCompare(b, undefined, { sensitivity: "base" }));
  }, [available]);

  const effectiveBankMoreFilter: "all" | string =
    bankMoreCompanyFilter === "all" || availableBankCompanies.includes(bankMoreCompanyFilter)
      ? bankMoreCompanyFilter
      : "all";

  const displayedBankMore = useMemo(() => {
    if (effectiveBankMoreFilter === "all") return available;
    return available.filter((rr) => (rr.bullet?.company ?? "").trim() === effectiveBankMoreFilter);
  }, [available, effectiveBankMoreFilter]);

  const buildSavePayload = (newBullets: SelectedBullet[]) => ({
    summary_text: useEditorStore.getState().summaryText,
    selected_bullets: newBullets.map((b, i) => ({
      source_bullet_id: b.source_bullet_id,
      role_company: b.role_company,
      role_title: b.role_title,
      role_city: b.role_city ?? null,
      role_country: b.role_country ?? null,
      role_product: b.role_product ?? null,
      date_range: b.date_range ?? null,
      original_text: b.original_text,
      rewritten_text: b.rewritten_text,
      display_mode: b.display_mode ?? "expanded",
      relevance_score: b.relevance_score ?? undefined,
      sort_order: i,
      preserved: b.preserved ?? undefined,
    })),
    competencies: useEditorStore.getState().competencies,
    role_display_modes: version?.role_display_modes ?? {},
    condensed_lines: version?.condensed_lines ?? {},
  });

  const handleSave = async () => {
    const store = useEditorStore.getState();
    const saved = await saveVersion.mutateAsync(buildSavePayload(store.bullets));
    onSaveSuccess?.(saved.version_id);
  };

  const handleGenerate = async () => {
    if (!app?.jd_text?.trim()) return;
    setRegenerateConfirmOpen(false);
    try {
      const result = await generate.mutateAsync({
        jd_text: app.jd_text.trim(),
        dynamic_prompt: app.dynamic_prompt || null,
        company_profile: app.company_profile?.trim() || null,
      });
      onGenerateSuccess?.(result.version_id);
    } catch {
      /* toast from useGenerate onError */
    }
  };

  const onGenerateClick = () => {
    if (versions.length > 0) {
      setRegenerateConfirmOpen(true);
    } else {
      handleGenerate();
    }
  };

  const handleRemove = async (sb: SelectedBullet) => {
    const next = bullets.filter((b) => b.selected_bullet_id !== sb.selected_bullet_id);
    setBullets(next);
    const res = await saveVersion.mutateAsync(buildSavePayload(next));
    onSaveSuccess?.(res.version_id);
  };

  const maxBulletsPerRole = profile?.max_bullets_per_role ?? 5;
  const minBulletsPerRole = profile?.min_bullets_per_role ?? 3;

  const performAdd = async (rr: RelevanceRanking & { bullet?: (typeof bankBullets)[0] }) => {
    const b = rr.bullet;
    if (!b) return;
    const dr = formatDateRange(b);
    const bankHtml = normalizeUserRichText(b.bullet_text);
    const newItem: SelectedBullet = {
      selected_bullet_id: `temp_${b.bullet_id}`,
      source_bullet_id: b.bullet_id,
      role_company: b.company,
      role_title: b.job_title,
      role_city: b.city ?? null,
      role_country: b.country ?? null,
      role_product: b.product ?? null,
      date_range: dr,
      original_text: bankHtml,
      rewritten_text: bankHtml,
      display_mode: "expanded",
      relevance_score: rr.relevance_score,
      matched_jd_requirements: [],
    };
    const next = [...bullets, newItem];
    setBullets(next);
    const res = await saveVersion.mutateAsync(buildSavePayload(next));
    onSaveSuccess?.(res.version_id);
  };

  const requestAdd = (rr: RelevanceRanking & { bullet?: (typeof bankBullets)[0] }) => {
    const b = rr.bullet;
    if (!b) return;
    const n = bullets.filter((x) => x.role_company === b.company && x.role_title === b.job_title).length;
    if (n >= maxBulletsPerRole) {
      setOverLimitAdd({ rr, currentCount: n, maxPerRole: maxBulletsPerRole });
      return;
    }
    void performAdd(rr);
  };

  const competenciesPlain = useMemo(() => {
    return competencies
      .filter((c) => !c.omitted)
      .map((c) => `${c.category}: ${c.skills.join(", ")}`)
      .join("\n");
  }, [competencies]);

  const bulletsPlainText = useMemo(() => {
    const lines: string[] = [];
    for (const { company, bullets: companyBullets } of groupedByCompany) {
      const companyMode = version?.role_display_modes?.[company];
      const condensedLineRaw =
        (version?.condensed_lines?.[company] ?? "").trim() ||
        (companyMode === "condensed"
          ? (companyBullets[0]?.rewritten_text || companyBullets[0]?.original_text || "").trim()
          : "");
      const showCondensedBlock = companyMode === "condensed" && condensedLineRaw.length > 0;
      if (showCondensedBlock) {
        const t = richTextToPlain(normalizeUserRichText(condensedLineRaw));
        if (t) lines.push(t);
      } else {
        for (const b of companyBullets) {
          const t = richTextToPlain(b.rewritten_text || b.original_text || "");
          if (t) lines.push(t);
        }
      }
    }
    if (earlyCareerSectionBullets.length > 0) {
      lines.push(earlyCareersHeading);
      for (const b of earlyCareerSectionBullets) {
        const prefix = [b.role_title, b.role_company].filter(Boolean).join(", ");
        const body = richTextToPlain(b.rewritten_text || b.original_text || "");
        if (body) lines.push(prefix ? `${prefix}: ${body}` : body);
      }
    }
    return lines.join("\n");
  }, [groupedByCompany, version, earlyCareerSectionBullets, earlyCareersHeading]);

  if (!versionId) {
    return (
      <div className="bg-white rounded-2xl border border-outline-variant/20 p-8 text-center text-on-surface-variant">
        <p>Generate recommendations to see bullets, summary, and skills for this role.</p>
      </div>
    );
  }

  return (
    <div className="flex flex-col gap-6 min-h-0">
      <div className="flex flex-wrap items-center justify-between gap-3 sticky top-0 z-10 bg-surface-container-lowest/95 backdrop-blur px-4 py-5">
        <h2 className="text-sm font-bold text-on-surface">Your recommendations</h2>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={onGenerateClick}
            disabled={editingLocked || !app?.jd_text?.trim() || !canGenerate}
            className="inline-flex items-center gap-1.5 px-3 py-2 bg-surface-container-high hover:bg-surface-container-highest text-on-surface text-sm font-medium rounded-lg disabled:opacity-50 disabled:pointer-events-none"
            title={!app?.jd_text?.trim() ? "Add a job description first" : !canGenerate && !isGenerating ? "5 generations in progress — wait" : undefined}
          >
            <Zap className="w-4 h-4" />
            {generate.isPending
              ? "Processing"
              : !canGenerate && !isGenerating
                ? "Wait"
                : versions.length > 0
                  ? "Regenerate"
                  : "Generate"}
          </button>
          {regenerateConfirmOpen && (
            <ConfirmationModal
              title="Regenerate recommendations"
              message="Re-generating will create a new version. Previous checker and HR results will remain on the prior version. You can switch between versions in the history."
              confirmLabel="Regenerate"
              onConfirm={handleGenerate}
              onCancel={() => setRegenerateConfirmOpen(false)}
              isLoading={generate.isPending}
            />
          )}
          {versions.length > 0 && (
            <div className="relative">
              <button
                type="button"
                onClick={() => setVersionDropdownOpen((o) => !o)}
                disabled={editingLocked}
                className="inline-flex items-center gap-1.5 px-3 py-2 bg-surface-container-high hover:bg-surface-container-highest text-on-surface text-sm font-medium rounded-lg disabled:opacity-50"
              >
                <History className="w-4 h-4" />
                View previous version
              </button>
              {versionDropdownOpen && (
                <>
                  <div
                    className="fixed inset-0 z-40"
                    aria-hidden="true"
                    onClick={() => setVersionDropdownOpen(false)}
                  />
                  <div className="absolute right-0 top-full mt-1 z-50 w-64 max-h-72 overflow-auto rounded-xl border border-outline-variant/30 bg-white shadow-lg p-2">
                    <VersionHistory
                      appId={appId}
                      versions={versions}
                      currentVersionId={versionId}
                      onVersionSelect={(id) => {
                        onVersionSelect?.(id);
                        setVersionDropdownOpen(false);
                      }}
                    />
                  </div>
                </>
              )}
            </div>
          )}
          <button
            type="button"
            onClick={handleSave}
            disabled={editingLocked || saveVersion.isPending}
            className="px-4 py-2 bg-primary text-white text-sm font-medium rounded-lg disabled:opacity-50"
          >
            {saveVersion.isPending ? "Saving…" : "Save version"}
          </button>
        </div>
      </div>

      <section className="rounded-2xl border border-outline-variant/20 bg-white p-4 md:p-6 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="text-[10px] font-bold text-outline uppercase tracking-wider">Suggested summary</h3>
            <button
              type="button"
              onClick={() => copyText("Summary", summaryText.replace(/<[^>]*>/g, " ").replace(/\s+/g, " ").trim())}
              disabled={editingLocked}
              className="inline-flex items-center gap-1 text-xs font-medium text-primary hover:underline disabled:opacity-50"
            >
            <Copy className="w-3.5 h-3.5" /> Copy plain text
          </button>
        </div>
        <EditorContent editor={editor} />
      </section>

      <section className="rounded-2xl border border-outline-variant/20 bg-white p-4 md:p-6 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="text-[10px] font-bold text-outline uppercase tracking-wider">Recommended bullets</h3>
          <div className="flex items-center gap-2">
            {bulletsPlainText && (
              <button
                type="button"
                onClick={() => copyText("All bullets", bulletsPlainText)}
                disabled={editingLocked}
                className="inline-flex items-center gap-1 text-xs font-medium text-primary hover:underline disabled:opacity-50"
              >
                <Copy className="w-3.5 h-3.5" /> Copy all
              </button>
            )}
            <p className="text-xs text-on-surface-variant hidden sm:inline">
              Grouped by company (latest first). Use <span className="font-medium text-on-surface">On resume</span> to
              hide a company from print preview and exports only. Switch between Tailored and Original per bullet.
            </p>
          </div>
        </div>
        {recommendationsAreEarlyCareerOnly && (
          <p className="text-xs text-amber-900 bg-amber-50 border border-amber-200 rounded-lg px-3 py-2">
            This version only includes roles marked <span className="font-medium">early career</span> in your bank.
            Add bullets from &quot;More from your bank&quot; below or regenerate with a fuller JD match.
          </p>
        )}
        <div className="space-y-6">
          {groupedByCompany.map(({ company, bullets: companyBullets }) => {
            const isCollapsed = collapsedCompanies.has(company);
            const minBulletWarnings: string[] = [];
            const companyMode = version?.role_display_modes?.[company];
            const condensedLineRaw =
              (version?.condensed_lines?.[company] ?? "").trim() ||
              (companyMode === "condensed"
                ? (companyBullets[0]?.rewritten_text || companyBullets[0]?.original_text || "").trim()
                : "");
            const showCondensedBlock = companyMode === "condensed" && condensedLineRaw.length > 0;
            const getCompanyBulletsText = () => {
              if (showCondensedBlock) {
                return richTextToPlain(normalizeUserRichText(condensedLineRaw));
              }
              return companyBullets
                .map((b) => richTextToPlain(b.rewritten_text || b.original_text || ""))
                .filter(Boolean)
                .join("\n");
            };
            if (companyMode !== "condensed") {
              const byRole = new Map<string, typeof companyBullets>();
              for (const bb of companyBullets) {
                const k = `${bb.role_company}\0${bb.role_title}`;
                if (!byRole.has(k)) byRole.set(k, []);
                byRole.get(k)!.push(bb);
              }
              for (const [k, rbs] of byRole) {
                const expanded = rbs.filter((x) => (x.display_mode ?? "expanded") !== "condensed");
                if (expanded.length === 0) continue;
                const expandedNonEarly = expanded.filter(
                  (x) => bankById.get(x.source_bullet_id)?.early_career !== true
                );
                if (expandedNonEarly.length === 0) continue;
                if (expandedNonEarly.length < minBulletsPerRole) {
                  const ti = k.split("\0")[1] || "Role";
                  minBulletWarnings.push(
                    `${ti}: ${expandedNonEarly.length} expanded bullet(s); your profile suggests at least ${minBulletsPerRole} per expanded role.`
                  );
                }
              }
            }
            const positionKeys = distinctPositionKeysFromBullets(companyBullets);
            const exportState = companyResumeExportState(app?.resume_excluded_positions, positionKeys);
            return (
              <div key={company} className="rounded-xl border border-outline-variant/20 overflow-hidden">
                <div className="w-full flex items-center gap-2 px-4 py-3 bg-surface-container-low/50">
                  <button
                    type="button"
                    onClick={() => !editingLocked && toggleCompanyCollapsed(company)}
                    disabled={editingLocked}
                    className={`flex flex-1 min-w-0 items-center gap-2 text-left rounded-md -my-1 -ml-1 pl-1 pr-2 py-1 ${editingLocked ? "" : "hover:bg-surface-container-low/80"}`}
                  >
                    <div className="flex items-center gap-2 min-w-0 flex-1">
                      {isCollapsed ? (
                        <ChevronRight className="w-4 h-4 shrink-0 text-outline" />
                      ) : (
                        <ChevronDown className="w-4 h-4 shrink-0 text-outline" />
                      )}
                      <h4 className="text-sm font-semibold text-on-surface truncate normal-case">
                        {company}
                      </h4>
                      {companyMode === "condensed" && (
                        <span className="text-[10px] font-bold px-2 py-0.5 rounded-full bg-amber-100 text-amber-900 shrink-0">
                          Brief
                        </span>
                      )}
                      <span className="text-[10px] text-outline">
                        {companyMode === "condensed"
                          ? "condensed"
                          : `${companyBullets.length} bullet${companyBullets.length !== 1 ? "s" : ""}`}
                      </span>
                    </div>
                  </button>
                  <label
                    className="flex items-center gap-1.5 shrink-0 cursor-pointer select-none py-1"
                    title="Include this company on print preview, PDF, and Google Docs only"
                  >
                    <span className="text-[10px] font-medium text-on-surface-variant whitespace-nowrap hidden sm:inline">
                      On resume
                    </span>
                    <input
                      type="checkbox"
                      className="h-4 w-4 rounded border-outline-variant/50 text-primary shrink-0"
                      checked={exportState === "all_on"}
                      ref={(el) => {
                        if (el) el.indeterminate = exportState === "mixed";
                      }}
                      disabled={editingLocked || resumeSettingsPending || !app}
                      onChange={() =>
                        void setCompanyOnResumeExport(company, companyBullets, exportState !== "all_on")
                      }
                    />
                  </label>
                  <button
                    type="button"
                    onClick={() => {
                      const text = getCompanyBulletsText();
                      if (text) copyText(`${company} bullets`, text);
                    }}
                    disabled={editingLocked}
                    className="text-[10px] font-medium text-primary hover:underline shrink-0 disabled:opacity-50 py-1"
                  >
                    <Copy className="w-3 h-3 inline" /> Copy
                  </button>
                </div>
                {minBulletWarnings.length > 0 && (
                  <div className="px-4 py-2 text-xs bg-amber-50 border-t border-amber-200 text-amber-950 space-y-1">
                    {minBulletWarnings.map((w, i) => (
                      <p key={i}>{w}</p>
                    ))}
                  </div>
                )}
                {!isCollapsed &&
                  (showCondensedBlock ? (
                    <div className="px-4 pb-4 pt-3 border-t border-outline-variant/15 bg-surface-container-low/20">
                      <p className="text-[10px] font-bold text-outline uppercase tracking-wider mb-2">
                        Brief line (early career / condensed)
                      </p>
                      <div className="text-sm text-on-surface [&_strong]:font-semibold normal-case">
                        <RichTextDisplay html={normalizeUserRichText(condensedLineRaw)} />
                      </div>
                    </div>
                  ) : (
                    <ul className="space-y-3 p-4 pt-4">
                  {companyBullets.map((b) => {
            const isPreserved = Boolean(b.preserved);
            const changed = bulletTailoringChanged(b);
            const viewMode: BulletView = isPreserved
              ? "tailored"
              : bulletViewMode[b.selected_bullet_id] ?? "tailored";
            const effectiveView: BulletView = viewMode;
            const showOriginal = !isPreserved && effectiveView === "original";
            const showDiff = !isPreserved && effectiveView === "diff";
            const rel = relevanceToPercent(b.relevance_score);
            const relevanceBorder =
              rel >= 80 ? "border-l-4 border-l-emerald-500" : rel >= 50 ? "border-l-4 border-l-amber-500" : "border-l-4 border-l-rose-500";
            const flagColor =
              b.checker_status === "fail" || (b.checker_flag_reason && b.checker_status !== "dismissed")
                ? "rose"
                : b.nli_entailment_score != null && b.nli_entailment_score < 0.5
                  ? "rose"
                  : b.nli_entailment_score != null && b.nli_entailment_score < 0.7
                    ? "amber"
                    : "emerald";
            return (
              <li
                key={b.selected_bullet_id}
                className={`p-4 rounded-xl border border-outline-variant/25 bg-surface-container-low/40 space-y-2 ${relevanceBorder}`}
              >
                <div className="flex flex-nowrap items-center gap-2 justify-between min-w-0">
                  <div className="flex min-w-0 flex-1 flex-nowrap items-center gap-2 overflow-hidden">
                    <span
                      className={`text-[10px] font-bold px-2 py-0.5 rounded-full shrink-0 ${
                        flagColor === "emerald"
                          ? "bg-emerald-100 text-emerald-800"
                          : flagColor === "amber"
                            ? "bg-amber-100 text-amber-900"
                            : "bg-rose-100 text-rose-800"
                      }`}
                    >
                      {rel}% match
                    </span>
                    {isPreserved && (
                      <Tooltip content="Relevance met your preserve threshold — tailoring was skipped and bank text kept unchanged.">
                        <span className="inline-flex items-center gap-0.5 text-[10px] font-bold px-2 py-0.5 rounded-full shrink-0 bg-emerald-100 text-emerald-900 cursor-default">
                          <Lock className="w-3 h-3" />
                          Preserved
                        </span>
                      </Tooltip>
                    )}
                    {!isPreserved && !changed && (
                      <Tooltip content="AI was allowed to tailor this bullet but left it unchanged.">
                        <span className="text-[10px] font-bold px-2 py-0.5 rounded-full shrink-0 bg-slate-200/90 text-slate-800 cursor-default">
                          As-is
                        </span>
                      </Tooltip>
                    )}
                    {!isPreserved && changed && (
                      <Tooltip content="AI tailored this bullet to better fit the job description.">
                        <span className="text-[10px] font-bold px-2 py-0.5 rounded-full shrink-0 bg-sky-100 text-sky-900 cursor-default">
                          Tailored
                        </span>
                      </Tooltip>
                    )}
                    <span className="text-xs text-outline truncate min-w-0 basis-0 grow">
                      {b.role_title}
                      {b.role_product && ` – ${b.role_product}`}
                      {b.date_range && ` · ${b.date_range}`}
                      {(b.role_city || b.role_country) && (
                        <> · {[b.role_city, b.role_country].filter(Boolean).join(", ")}</>
                      )}
                    </span>
                  </div>
                  <div className="flex shrink-0 flex-nowrap gap-1 items-center">
                    {!isPreserved && changed && (
                      <>
                        <span className="text-[10px] text-outline mr-1">View:</span>
                        <button
                          type="button"
                          disabled={editingLocked}
                          onClick={() => setBulletView(b.selected_bullet_id, "tailored")}
                          className={`text-[10px] font-medium px-2 py-1 rounded border ${
                            effectiveView === "tailored"
                              ? "border-primary bg-primary/10 text-primary"
                              : "border-outline-variant/40 hover:bg-surface-container"
                          }`}
                        >
                          Tailored
                        </button>
                        <button
                          type="button"
                          disabled={editingLocked}
                          onClick={() => setBulletView(b.selected_bullet_id, "original")}
                          className={`text-[10px] font-medium px-2 py-1 rounded border ${
                            viewMode === "original"
                              ? "border-primary bg-primary/10 text-primary"
                              : "border-outline-variant/40 hover:bg-surface-container"
                          }`}
                        >
                          Original
                        </button>
                        <button
                          type="button"
                          disabled={editingLocked}
                          onClick={() => setBulletView(b.selected_bullet_id, "diff")}
                          className={`text-[10px] font-medium px-2 py-1 rounded border ${
                            effectiveView === "diff"
                              ? "border-primary bg-primary/10 text-primary"
                              : "border-outline-variant/40 hover:bg-surface-container"
                          }`}
                          title="Tracked changes vs bank text"
                        >
                          Diff
                        </button>
                      </>
                    )}
                    <button
                      type="button"
                      disabled={editingLocked}
                      className="text-[10px] font-medium px-2 py-1 rounded border border-outline-variant/40 hover:bg-surface-container inline-flex items-center gap-1 ml-1 disabled:opacity-50"
                      onClick={() =>
                        copyText(
                          "Bullet",
                          richTextToPlain(showOriginal ? b.original_text : b.rewritten_text)
                        )
                      }
                      title={showOriginal ? "Copy original" : "Copy tailored"}
                    >
                      <Copy className="w-3 h-3" /> Copy
                    </button>
                    <button
                      type="button"
                      onClick={() => handleRemove(b)}
                      disabled={editingLocked || saveVersion.isPending}
                      className="p-1.5 text-rose-600 hover:bg-rose-50 rounded"
                      title="Remove from recommendations"
                    >
                      <Minus className="w-4 h-4" />
                    </button>
                  </div>
                </div>
                {showDiff ? (
                  <div className="space-y-1 py-1">
                    <p className="text-[10px] text-outline uppercase tracking-wider">
                      Removed (bank) · Added (tailored)
                    </p>
                    <BulletTextDiff originalText={b.original_text} revisedText={b.rewritten_text} />
                  </div>
                ) : showOriginal ? (
                  <div className="text-sm text-on-surface-variant whitespace-pre-wrap py-1">
                    <RichTextDisplay html={b.original_text} />
                  </div>
                ) : (
                  <RichBulletField
                    bulletId={b.selected_bullet_id}
                    value={b.rewritten_text}
                    onChange={(text) => updateBullet(b.selected_bullet_id, { rewritten_text: text })}
                    disabled={editingLocked}
                  />
                )}
                    {b.nli_entailment_score != null && !showOriginal && !showDiff && (
                      <div className="flex items-center gap-2">
                        <div
                          className={`h-1.5 flex-1 max-w-28 rounded-full overflow-hidden ${
                            b.nli_entailment_score >= 0.7
                              ? "bg-emerald-500"
                              : b.nli_entailment_score >= 0.5
                                ? "bg-amber-500"
                                : "bg-rose-500"
                          }`}
                          style={{ width: `${Math.min(100, b.nli_entailment_score * 100)}%` }}
                        />
                        <span className="text-[10px] text-outline">NLI {(b.nli_entailment_score * 100).toFixed(0)}%</span>
                      </div>
                    )}
                    {(b.checker_status === "fail" || b.checker_flag_reason) &&
                      b.checker_status !== "dismissed" &&
                      !showOriginal &&
                      !showDiff && (
                      <div className="flex items-center gap-2">
                        <p className="text-[10px] text-rose-600 flex-1">{b.checker_flag_reason ?? "Flagged"}</p>
                        <button
                          type="button"
                          onClick={() => dismissFlag.mutate(b.selected_bullet_id)}
                          disabled={editingLocked || dismissFlag.isPending}
                          className="text-[10px] font-medium text-on-surface-variant hover:text-primary flex items-center gap-0.5"
                        >
                          <X className="w-3 h-3" /> Dismiss
                        </button>
                      </div>
                    )}
                    {!showOriginal && !showDiff && (
                    <div className="flex gap-1 pt-1">
                      <button
                        type="button"
                        onClick={async () => {
                          try {
                            const res = await improveBullet.mutateAsync({
                              selected_bullet_id: b.selected_bullet_id,
                            });
                            if (res.success) {
                              updateBullet(b.selected_bullet_id, {
                                rewritten_text: normalizeUserRichText(res.rewritten_text),
                              });
                            }
                          } catch {
                            /* toast from hook */
                          }
                        }}
                        disabled={editingLocked || improveBullet.isPending}
                        className="p-1.5 text-on-surface-variant hover:text-primary hover:bg-primary/10 rounded"
                        title="AI improve"
                      >
                        <Sparkles className="w-4 h-4" />
                      </button>
                      <button
                        type="button"
                        onClick={async () => {
                          const { start, end } = parseDateRange(b.date_range ?? undefined);
                          await createBullet.mutateAsync({
                            company: b.role_company,
                            job_title: b.role_title,
                            date_range_start: start,
                            date_range_end: end,
                            bullet_text: richTextToPlain(b.rewritten_text),
                          });
                        }}
                        disabled={editingLocked || createBullet.isPending}
                        className="p-1.5 text-on-surface-variant hover:text-primary hover:bg-primary/10 rounded"
                        title="Save tailored text to bullet bank"
                      >
                        <Save className="w-4 h-4" />
                      </button>
                    </div>
                    )}
              </li>
            );
          })}
                    </ul>
                  ))}
              </div>
            );
          })}
          {earlyCareerSectionBullets.length > 0 && (
            <div className="rounded-xl border border-outline-variant/20 overflow-hidden">
              <div className="w-full flex flex-wrap items-center justify-between gap-x-3 gap-y-2 px-4 py-3 bg-surface-container-low/50">
                <h4 className="text-sm font-semibold text-on-surface normal-case min-w-0 flex-1">
                  {earlyCareersHeading}
                </h4>
                <div className="flex items-center gap-3 shrink-0">
                  <label
                    className="flex items-center gap-1.5 cursor-pointer select-none"
                    title="Include Early Careers on print preview, PDF, and Google Docs only"
                  >
                    <span className="text-[10px] font-medium text-on-surface-variant whitespace-nowrap hidden sm:inline">
                      On resume
                    </span>
                    <input
                      type="checkbox"
                      className="h-4 w-4 rounded border-outline-variant/50 text-primary shrink-0"
                      checked={includeEarlyOnResume}
                      disabled={editingLocked || resumeSettingsPending || !app}
                      onChange={(e) => void setEarlyCareersOnResumeExport(e.target.checked)}
                    />
                  </label>
                  <button
                    type="button"
                    onClick={() => {
                      const block = [
                        earlyCareersHeading,
                        ...earlyCareerSectionBullets.map((b) => {
                          const prefix = [b.role_title, b.role_company].filter(Boolean).join(", ");
                          const body = richTextToPlain(b.rewritten_text || b.original_text || "");
                          return prefix && body ? `${prefix}: ${body}` : body || prefix;
                        }),
                      ]
                        .filter(Boolean)
                        .join("\n");
                      if (block) void copyText("Early careers", block);
                    }}
                    disabled={editingLocked}
                    className="text-[10px] font-medium text-primary hover:underline shrink-0 disabled:opacity-50"
                  >
                    <Copy className="w-3 h-3 inline" /> Copy section
                  </button>
                </div>
              </div>
              <ul className="space-y-3 p-4 pt-4 border-t border-outline-variant/15">
                {earlyCareerSectionBullets.map((b) => {
                  const isPreserved = Boolean(b.preserved);
                  const changed = bulletTailoringChanged(b);
                  const viewMode: BulletView = isPreserved
                    ? "tailored"
                    : bulletViewMode[b.selected_bullet_id] ?? "tailored";
                  const effectiveView: BulletView = viewMode;
                  const showOriginal = !isPreserved && effectiveView === "original";
                  const showDiff = !isPreserved && effectiveView === "diff";
                  const rel = relevanceToPercent(b.relevance_score);
                  const relevanceBorder =
                    rel >= 80 ? "border-l-4 border-l-emerald-500" : rel >= 50 ? "border-l-4 border-l-amber-500" : "border-l-4 border-l-rose-500";
                  const flagColor =
                    b.checker_status === "fail" || (b.checker_flag_reason && b.checker_status !== "dismissed")
                      ? "rose"
                      : b.nli_entailment_score != null && b.nli_entailment_score < 0.5
                        ? "rose"
                        : b.nli_entailment_score != null && b.nli_entailment_score < 0.7
                          ? "amber"
                          : "emerald";
                  const roleCompanyLine = [b.role_title, b.role_company].filter(Boolean).join(", ");
                  return (
                    <li
                      key={b.selected_bullet_id}
                      className={`p-4 rounded-xl border border-outline-variant/25 bg-surface-container-low/40 space-y-2 ${relevanceBorder}`}
                    >
                      <p className="text-sm font-semibold text-on-surface normal-case">
                        {roleCompanyLine}
                        {roleCompanyLine ? ":" : null}
                      </p>
                      <div className="flex flex-nowrap items-center gap-2 justify-between min-w-0">
                        <div className="flex min-w-0 flex-1 flex-nowrap items-center gap-2 overflow-hidden">
                          <span
                            className={`text-[10px] font-bold px-2 py-0.5 rounded-full shrink-0 ${
                              flagColor === "emerald"
                                ? "bg-emerald-100 text-emerald-800"
                                : flagColor === "amber"
                                  ? "bg-amber-100 text-amber-900"
                                  : "bg-rose-100 text-rose-800"
                            }`}
                          >
                            {rel}% match
                          </span>
                          {isPreserved && (
                            <Tooltip content="Relevance met your preserve threshold — tailoring was skipped and bank text kept unchanged.">
                              <span className="inline-flex items-center gap-0.5 text-[10px] font-bold px-2 py-0.5 rounded-full shrink-0 bg-emerald-100 text-emerald-900 cursor-default">
                                <Lock className="w-3 h-3" />
                                Preserved
                              </span>
                            </Tooltip>
                          )}
                          {!isPreserved && !changed && (
                            <Tooltip content="AI was allowed to tailor this bullet but left it unchanged.">
                              <span className="text-[10px] font-bold px-2 py-0.5 rounded-full shrink-0 bg-slate-200/90 text-slate-800 cursor-default">
                                As-is
                              </span>
                            </Tooltip>
                          )}
                          {!isPreserved && changed && (
                            <Tooltip content="AI tailored this bullet to better fit the job description.">
                              <span className="text-[10px] font-bold px-2 py-0.5 rounded-full shrink-0 bg-sky-100 text-sky-900 cursor-default">
                                Tailored
                              </span>
                            </Tooltip>
                          )}
                          <span className="text-xs text-outline truncate min-w-0 basis-0 grow">
                            {b.date_range}
                            {(b.role_city || b.role_country) && (
                              <> · {[b.role_city, b.role_country].filter(Boolean).join(", ")}</>
                            )}
                          </span>
                        </div>
                        <div className="flex shrink-0 items-center gap-1">
                          {!isPreserved && (
                            <>
                              <button
                                type="button"
                                className={`text-[10px] font-medium px-2 py-1 rounded border ${
                                  effectiveView === "tailored"
                                    ? "border-primary bg-primary/10 text-primary"
                                    : "border-outline-variant/40 text-on-surface-variant"
                                }`}
                                onClick={() => setBulletView(b.selected_bullet_id, "tailored")}
                                disabled={editingLocked}
                              >
                                Tailored
                              </button>
                              <button
                                type="button"
                                className={`text-[10px] font-medium px-2 py-1 rounded border ${
                                  effectiveView === "original"
                                    ? "border-primary bg-primary/10 text-primary"
                                    : "border-outline-variant/40 text-on-surface-variant"
                                }`}
                                onClick={() => setBulletView(b.selected_bullet_id, "original")}
                                disabled={editingLocked}
                              >
                                Original
                              </button>
                              <button
                                type="button"
                                className={`text-[10px] font-medium px-2 py-1 rounded border ${
                                  effectiveView === "diff"
                                    ? "border-primary bg-primary/10 text-primary"
                                    : "border-outline-variant/40 text-on-surface-variant"
                                }`}
                                onClick={() => setBulletView(b.selected_bullet_id, "diff")}
                                disabled={editingLocked}
                              >
                                Diff
                              </button>
                            </>
                          )}
                          <button
                            type="button"
                            disabled={editingLocked}
                            className="text-[10px] font-medium px-2 py-1 rounded border border-outline-variant/40 hover:bg-surface-container inline-flex items-center gap-1 ml-1 disabled:opacity-50"
                            onClick={() =>
                              copyText(
                                "Bullet",
                                richTextToPlain(showOriginal ? b.original_text : b.rewritten_text)
                              )
                            }
                            title={showOriginal ? "Copy original" : "Copy tailored"}
                          >
                            <Copy className="w-3 h-3" /> Copy
                          </button>
                          <button
                            type="button"
                            onClick={() => handleRemove(b)}
                            disabled={editingLocked || saveVersion.isPending}
                            className="p-1.5 text-rose-600 hover:bg-rose-50 rounded"
                            title="Remove from recommendations"
                          >
                            <Minus className="w-4 h-4" />
                          </button>
                        </div>
                      </div>
                      {showDiff ? (
                        <div className="space-y-1 py-1">
                          <p className="text-[10px] text-outline uppercase tracking-wider">
                            Removed (bank) · Added (tailored)
                          </p>
                          <BulletTextDiff originalText={b.original_text} revisedText={b.rewritten_text} />
                        </div>
                      ) : showOriginal ? (
                        <div className="text-sm text-on-surface-variant whitespace-pre-wrap py-1">
                          <RichTextDisplay html={b.original_text} />
                        </div>
                      ) : (
                        <RichBulletField
                          bulletId={b.selected_bullet_id}
                          value={b.rewritten_text}
                          onChange={(text) => updateBullet(b.selected_bullet_id, { rewritten_text: text })}
                          disabled={editingLocked}
                        />
                      )}
                      {b.nli_entailment_score != null && !showOriginal && !showDiff && (
                        <div className="flex items-center gap-2">
                          <div
                            className={`h-1.5 flex-1 max-w-28 rounded-full overflow-hidden ${
                              b.nli_entailment_score >= 0.7
                                ? "bg-emerald-500"
                                : b.nli_entailment_score >= 0.5
                                  ? "bg-amber-500"
                                  : "bg-rose-500"
                            }`}
                            style={{ width: `${Math.min(100, b.nli_entailment_score * 100)}%` }}
                          />
                          <span className="text-[10px] text-outline">
                            NLI {(b.nli_entailment_score * 100).toFixed(0)}%
                          </span>
                        </div>
                      )}
                      {(b.checker_status === "fail" || b.checker_flag_reason) &&
                        b.checker_status !== "dismissed" &&
                        !showOriginal &&
                        !showDiff && (
                          <div className="flex items-center gap-2">
                            <p className="text-[10px] text-rose-600 flex-1">{b.checker_flag_reason ?? "Flagged"}</p>
                            <button
                              type="button"
                              onClick={() => dismissFlag.mutate(b.selected_bullet_id)}
                              disabled={editingLocked || dismissFlag.isPending}
                              className="text-[10px] font-medium text-on-surface-variant hover:text-primary flex items-center gap-0.5"
                            >
                              <X className="w-3 h-3" /> Dismiss
                            </button>
                          </div>
                        )}
                      {!showOriginal && !showDiff && (
                        <div className="flex gap-1 pt-1">
                          <button
                            type="button"
                            onClick={async () => {
                              try {
                                const res = await improveBullet.mutateAsync({
                                  selected_bullet_id: b.selected_bullet_id,
                                });
                                if (res.success) {
                                  updateBullet(b.selected_bullet_id, {
                                    rewritten_text: normalizeUserRichText(res.rewritten_text),
                                  });
                                }
                              } catch {
                                /* toast from hook */
                              }
                            }}
                            disabled={editingLocked || improveBullet.isPending}
                            className="p-1.5 text-on-surface-variant hover:text-primary hover:bg-primary/10 rounded"
                            title="AI improve"
                          >
                            <Sparkles className="w-4 h-4" />
                          </button>
                          <button
                            type="button"
                            onClick={async () => {
                              const { start, end } = parseDateRange(b.date_range ?? undefined);
                              await createBullet.mutateAsync({
                                company: b.role_company,
                                job_title: b.role_title,
                                date_range_start: start,
                                date_range_end: end,
                                bullet_text: richTextToPlain(b.rewritten_text),
                              });
                            }}
                            disabled={editingLocked || createBullet.isPending}
                            className="p-1.5 text-on-surface-variant hover:text-primary hover:bg-primary/10 rounded"
                            title="Save tailored text to bullet bank"
                          >
                            <Save className="w-4 h-4" />
                          </button>
                        </div>
                      )}
                    </li>
                  );
                })}
              </ul>
            </div>
          )}
        </div>

        {available.length > 0 && (
          <div className="pt-4 border-t border-outline-variant/20">
            <div className="flex flex-col gap-2 mb-2">
              <h4 className="text-[10px] font-bold text-outline uppercase">More from your bank (by relevance)</h4>
              {availableBankCompanies.length > 0 && (
                <div
                  className="flex flex-wrap items-center gap-1.5"
                  role="tablist"
                  aria-label="Filter bank bullets by company"
                >
                  <button
                    type="button"
                    role="tab"
                    aria-selected={effectiveBankMoreFilter === "all"}
                    onClick={() => setBankMoreCompanyFilter("all")}
                    className={`rounded-lg px-2.5 py-1 text-[11px] font-medium transition-colors ${
                      effectiveBankMoreFilter === "all"
                        ? "bg-primary/15 text-primary"
                        : "bg-surface-container-low text-on-surface-variant hover:bg-surface-container"
                    }`}
                  >
                    All
                  </button>
                  {availableBankCompanies.map((co) => (
                    <button
                      key={co}
                      type="button"
                      role="tab"
                      aria-selected={effectiveBankMoreFilter === co}
                      onClick={() => setBankMoreCompanyFilter(co)}
                      title={co}
                      className={`max-w-[10rem] truncate rounded-lg px-2.5 py-1 text-[11px] font-medium transition-colors ${
                        effectiveBankMoreFilter === co
                          ? "bg-primary/15 text-primary"
                          : "bg-surface-container-low text-on-surface-variant hover:bg-surface-container"
                      }`}
                    >
                      {co}
                    </button>
                  ))}
                </div>
              )}
            </div>
            <ul className="space-y-2 max-h-72 overflow-y-auto">
              {displayedBankMore.slice(0, 40).map((rr) => (
                <li
                  key={rr.bullet_id}
                  className={`p-3 bg-surface-container rounded-lg flex items-start justify-between gap-2 ${
                    rr.isSimilarToSelected ? "opacity-70" : ""
                  }`}
                >
                  <div className="min-w-0 flex-1">
                    {rr.bullet && (
                      <>
                        <div className="flex flex-wrap items-center gap-1">
                          <span className="text-outline text-[10px]">
                            {rr.bullet.company} · {rr.bullet.job_title}
                          </span>
                          {rr.isSimilarToSelected && (
                            <span className="text-[9px] px-1.5 py-0.5 rounded bg-amber-100 text-amber-800 font-medium">
                              Similar to selected
                            </span>
                          )}
                        </div>
                        <div className="mt-0.5 text-sm line-clamp-2">
                          <RichTextDisplay html={rr.bullet.bullet_text} />
                        </div>
                        <div className="mt-1 h-1 bg-outline-variant/20 rounded-full overflow-hidden">
                          <div
                            className="h-full bg-primary/70 rounded-full"
                            style={{ width: `${relevanceToPercent(rr.relevance_score)}%` }}
                          />
                        </div>
                      </>
                    )}
                  </div>
                  <button
                    type="button"
                    onClick={() => requestAdd(rr)}
                    disabled={editingLocked || saveVersion.isPending}
                    className="shrink-0 p-1.5 text-primary hover:bg-primary/10 rounded"
                  >
                    <Plus className="w-4 h-4" />
                  </button>
                </li>
              ))}
            </ul>
          </div>
        )}
      </section>

      {competencies.length > 0 && (
        <section className="rounded-2xl border border-outline-variant/20 bg-white p-4 md:p-6 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3 className="text-[10px] font-bold text-outline uppercase tracking-wider">Skills & competencies</h3>
            <button
              type="button"
              onClick={() => copyText("Competencies", competenciesPlain)}
              disabled={editingLocked}
              className="inline-flex items-center gap-1 text-xs font-medium text-primary hover:underline disabled:opacity-50"
            >
              <Copy className="w-3.5 h-3.5" /> Copy all
            </button>
          </div>
          <div className="space-y-3 text-sm">
            {competencies.map((c) => (
              <div key={c.category}>
                <div className="flex items-center gap-2 mb-1">
                  <div className="font-medium text-on-surface uppercase text-xs">{c.category}</div>
                  <label className="flex items-center gap-1.5 text-[10px] text-on-surface-variant cursor-pointer">
                    <input
                      type="checkbox"
                      checked={!c.omitted}
                      onChange={(e) => updateCompetency(c.category, { omitted: !e.target.checked })}
                      disabled={editingLocked}
                      className="rounded"
                    />
                    Include
                  </label>
                </div>
                {!c.omitted && (
                  <ul className="list-none space-y-0.5 [&>li]:flex [&>li]:gap-2 [&>li]:before:content-['\25AA'] [&>li]:before:text-on-surface-variant [&>li]:before:shrink-0">
                    {c.skills.map((s, idx) => (
                      <EditableSkill
                        key={`${c.category}-${idx}`}
                        value={s}
                        disabled={editingLocked}
                        onSave={(v) => {
                          const newSkills = [...c.skills];
                          newSkills[idx] = v;
                          updateCompetency(c.category, { skills: newSkills });
                        }}
                      />
                    ))}
                  </ul>
                )}
              </div>
            ))}
          </div>
        </section>
      )}

      {overLimitAdd && (
        <BulletOverLimitModal
          open
          company={overLimitAdd.rr.bullet?.company ?? ""}
          title={overLimitAdd.rr.bullet?.job_title ?? ""}
          currentCount={overLimitAdd.currentCount}
          maxPerRole={overLimitAdd.maxPerRole}
          isLoading={saveVersion.isPending}
          onCancel={() => setOverLimitAdd(null)}
          onConfirm={async () => {
            const payload = overLimitAdd;
            setOverLimitAdd(null);
            if (payload) await performAdd(payload.rr);
          }}
        />
      )}
    </div>
  );
}
