import { useEffect, useMemo, useState } from "react";
import {
  Check,
  ChevronDown,
  ChevronRight,
  ChevronUp,
  ListChecks,
  Loader2,
  Sparkles,
} from "lucide-react";
import toast from "react-hot-toast";
import {
  useAddBulletFromGap,
  useApplicationVersion,
  useVerifyGapAddressed,
} from "@/hooks/useApplications";
import { useBulletBank } from "@/hooks/useBulletBank";
import { Select } from "@/components/common/Select";
import type { BulletBankEntry } from "@/types/bulletBank";
import type { HRReportGapStored, SelectedBullet } from "@/types";

export type AddressGapsColumn = "all" | "gaps-only" | "recommendations-only";

interface Props {
  appId: string;
  versionId: string | null;
  onVersionChange?: (versionId: string) => void;
  /** Hide the large intro card when embedded in the HR Review split layout */
  embedInSplitLayout?: boolean;
  /** Which slice to render (split page uses gaps-only + recommendations-only) */
  column?: AddressGapsColumn;
}

function gapKey(vid: string, idx: number) {
  return `${vid}-gap-${idx}`;
}

type PlacementOption = {
  key: string;
  label: string;
  company: string;
  title: string;
  dateRange: string | null;
};

function formatBankDateRange(b: BulletBankEntry): string | null {
  if (b.date_range_start || b.date_range_end) {
    const a = b.date_range_start?.trim() || "";
    const e = b.date_range_end?.trim() || "";
    if (a && e) return `${a} – ${e}`;
    return a || e || null;
  }
  return null;
}

function buildPlacementOptions(
  bulletId: string | undefined,
  bankById: Map<string, BulletBankEntry>,
  selected: SelectedBullet[]
): PlacementOption[] {
  const bank = bulletId ? bankById.get(bulletId) : undefined;
  const opts: PlacementOption[] = [];
  if (bank) {
    const dr = formatBankDateRange(bank);
    opts.push({
      key: "bank",
      label: `${bank.company} · ${bank.job_title}${dr ? ` · ${dr}` : ""} (suggested bullet’s role)`,
      company: bank.company,
      title: bank.job_title,
      dateRange: dr,
    });
  }
  const seen = new Set<string>();
  for (const sb of selected) {
    const dr = sb.date_range?.trim() || null;
    const sig = `${sb.role_company}\0${sb.role_title}\0${dr ?? ""}`;
    if (seen.has(sig)) continue;
    seen.add(sig);
    const bankDr = bank ? formatBankDateRange(bank) : null;
    const matchesBank =
      bank &&
      sb.role_company === bank.company &&
      sb.role_title === bank.job_title &&
      (bankDr === dr || (!bankDr && !dr));
    if (matchesBank) continue;
    opts.push({
      key: `sel_${sig}`,
      label: `${sb.role_company} · ${sb.role_title}${dr ? ` · ${dr}` : ""} (on resume)`,
      company: sb.role_company,
      title: sb.role_title,
      dateRange: dr,
    });
  }
  return opts;
}

function buildAllPlacementOptions(
  mbBulletId: string | undefined,
  bankById: Map<string, BulletBankEntry>,
  selected: SelectedBullet[],
  allBank: BulletBankEntry[]
): PlacementOption[] {
  const base = buildPlacementOptions(mbBulletId, bankById, selected);
  const sigSeen = new Set(base.map((o) => `${o.company}\0${o.title}\0${o.dateRange ?? ""}`));
  for (const b of allBank) {
    const dr = formatBankDateRange(b);
    const sig = `${b.company}\0${b.job_title}\0${dr ?? ""}`;
    if (sigSeen.has(sig)) continue;
    sigSeen.add(sig);
    base.push({
      key: `bankrole_${sig}`,
      label: `${b.company} · ${b.job_title}${dr ? ` · ${dr}` : ""} (bullet bank)`,
      company: b.company,
      title: b.job_title,
      dateRange: dr,
    });
  }
  base.push({
    key: "manual",
    label: "Other — enter company, job title, and dates below",
    company: "",
    title: "",
    dateRange: null,
  });
  return base;
}

export default function AddressGapsPanel({
  appId,
  versionId,
  onVersionChange,
  embedInSplitLayout = false,
  column = "all",
}: Props) {
  const { data: version } = useApplicationVersion(appId, versionId ?? undefined);
  const { data: bankBullets = [] } = useBulletBank();
  const addBullet = useAddBulletFromGap(appId, versionId ?? "");
  const verifyGap = useVerifyGapAddressed(appId, versionId ?? "");

  const bankById = useMemo(
    () => new Map(bankBullets.map((b) => [b.bullet_id, b])),
    [bankBullets]
  );

  const [skippedGaps, setSkippedGaps] = useState<Set<string>>(new Set());
  const [consideredRecs, setConsideredRecs] = useState<Set<number>>(new Set());
  const [verifyDraftByGap, setVerifyDraftByGap] = useState<Record<number, string>>({});
  const [verifyResultByGap, setVerifyResultByGap] = useState<
    Record<number, { addressed: boolean; reason: string }>
  >({});
  const [placementByGap, setPlacementByGap] = useState<Record<string, string>>({});
  const [manualPlacementByGap, setManualPlacementByGap] = useState<
    Record<number, { company: string; title: string; dateRange: string }>
  >({});
  const [issuesSectionOpen, setIssuesSectionOpen] = useState(true);
  const [actionsSectionOpen, setActionsSectionOpen] = useState(true);

  useEffect(() => {
    setSkippedGaps(new Set());
    setConsideredRecs(new Set());
    setVerifyDraftByGap({});
    setVerifyResultByGap({});
    setPlacementByGap({});
    setManualPlacementByGap({});
  }, [versionId]);

  const hr = version?.hr_report;
  const rawGaps: HRReportGapStored[] = hr?.gaps ?? [];
  const gapOrder = { not_addressed: 0, partially_addressed: 1, fully_addressed: 2 };
  const sortedGapsWithIndex = rawGaps
    .map((g, origIdx) => ({ g, origIdx }))
    .sort(
      (a, b) =>
        (gapOrder[(a.g.resume_status ?? "") as keyof typeof gapOrder] ?? 2) -
        (gapOrder[(b.g.resume_status ?? "") as keyof typeof gapOrder] ?? 2)
    );
  const recs = [...(hr?.recommendations ?? [])].sort(
    (a, b) => (a.priority ?? 999) - (b.priority ?? 999)
  );
  const selectedBullets = version?.selected_bullets ?? [];

  const selectedSourceIds = useMemo(
    () => new Set(selectedBullets.map((b) => b.source_bullet_id)),
    [selectedBullets]
  );

  const gapResolved = (g: HRReportGapStored, index: number) => {
    const bid = g.matching_bank_bullet?.bullet_id;
    if (bid && selectedSourceIds.has(bid)) return true;
    if (versionId != null && skippedGaps.has(gapKey(versionId, index))) return true;
    return false;
  };

  const totalItems = rawGaps.length + recs.length;
  const doneGaps = rawGaps.filter((g, i) => gapResolved(g, i)).length;
  const doneRecs = recs.filter((_, j) => consideredRecs.has(j)).length;
  const doneCount = doneGaps + doneRecs;

  const showGaps = column === "all" || column === "gaps-only";
  const showRecs = column === "all" || column === "recommendations-only";

  if (!versionId) {
    return (
      <p className="text-sm text-on-surface-variant">Generate recommendations and run HR review first.</p>
    );
  }

  if (!hr) {
    return (
      <div className="space-y-2 text-sm text-on-surface-variant">
        <p>No HR report on this version yet.</p>
        <p className="text-xs">
          {embedInSplitLayout ? (
            <>Use the <strong>dashboard above</strong> to start or re-do HR review.</>
          ) : (
            <>Run HR Review first, or pick a version that already has a report.</>
          )}
        </p>
      </div>
    );
  }

  if (column === "all" && rawGaps.length === 0 && recs.length === 0) {
    return (
      <div className="space-y-2">
        <p className="text-sm text-on-surface font-medium">No gaps or recommendations to address.</p>
        <p className="text-xs text-on-surface-variant">
          HR review did not list actionable gaps. You can still refine bullets in Your recommendations.
        </p>
      </div>
    );
  }

  if (column === "gaps-only" && rawGaps.length === 0) {
    return (
      <div className="rounded-2xl border border-outline-variant/20 bg-surface-container-low/50 p-4 md:p-6 space-y-1">
        <p className="text-sm text-on-surface font-medium">No issues listed</p>
        <p className="text-xs text-on-surface-variant">
          This review didn&apos;t flag JD gaps. Check <strong>Action &amp; recommendations</strong> for
          other notes.
        </p>
      </div>
    );
  }

  if (column === "recommendations-only" && recs.length === 0) {
    return (
      <div className="rounded-2xl border border-outline-variant/20 bg-surface-container-low/50 p-4 md:p-6 space-y-1">
        <p className="text-sm text-on-surface font-medium">No recommendations listed</p>
        <p className="text-xs text-on-surface-variant">
          Nothing extra here — see <strong>Issues</strong> if the reviewer flagged JD gaps.
        </p>
      </div>
    );
  }

  const runAddFromGap = async (
    gapIndex: number,
    bulletId: string | undefined,
    hasSuggestion: boolean
  ) => {
    const draft = (verifyDraftByGap[gapIndex] ?? "").trim();
    if (!hasSuggestion && !draft) {
      toast.error("Enter bullet text, then add to the resume.");
      return;
    }

    const placementOptions = buildAllPlacementOptions(
      bulletId,
      bankById,
      selectedBullets,
      bankBullets
    );
    const pk = gapKey(versionId!, gapIndex);
    const defaultChoice = hasSuggestion
      ? "bank"
      : placementOptions.find((o) => o.key !== "manual")?.key ?? "manual";
    const choice = placementByGap[pk] ?? defaultChoice;
    let opt = placementOptions.find((o) => o.key === choice) ?? placementOptions[0];

    if (choice === "manual") {
      const m = manualPlacementByGap[gapIndex] ?? { company: "", title: "", dateRange: "" };
      if (!m.company.trim() || !m.title.trim()) {
        toast.error("Enter company and job title (and dates if this is a new bank bullet).");
        return;
      }
      opt = {
        key: "manual",
        label: "",
        company: m.company.trim(),
        title: m.title.trim(),
        dateRange: m.dateRange.trim() || null,
      };
    }

    const payload: {
      gap_index: number;
      placement_role_company?: string;
      placement_role_title?: string;
      placement_date_range?: string | null;
      resume_bullet_text?: string;
    } = { gap_index: gapIndex };

    if (draft) {
      payload.resume_bullet_text = draft;
    }

    if (opt && opt.key !== "bank") {
      payload.placement_role_company = opt.company;
      payload.placement_role_title = opt.title;
      payload.placement_date_range = opt.dateRange;
    }

    const res = await addBullet.mutateAsync(payload);
    onVersionChange?.(res.version_id);
  };

  const gapsList = showGaps && rawGaps.length > 0 && (
    <div>
      {!embedInSplitLayout && (
        <h4 className="text-[10px] font-bold text-outline uppercase tracking-wider mb-2">
          Gaps vs. job description
        </h4>
      )}
      <ul className="space-y-2">
        {sortedGapsWithIndex.map(({ g, origIdx }) => {
          const mb = g.matching_bank_bullet;
          const hasSuggestion = Boolean(mb?.bullet_id);
          const added = mb?.bullet_id ? selectedSourceIds.has(mb.bullet_id) : false;
          const skipped = versionId != null && skippedGaps.has(gapKey(versionId, origIdx));
          const resolved = gapResolved(g, origIdx);
          const draft = verifyDraftByGap[origIdx] ?? "";
          const vres = verifyResultByGap[origIdx];
          const placementOptions = buildAllPlacementOptions(
            mb?.bullet_id,
            bankById,
            selectedBullets,
            bankBullets
          );
          const pk = versionId != null ? gapKey(versionId, origIdx) : "";
          const defaultPlacement = hasSuggestion
            ? "bank"
            : placementOptions.find((o) => o.key !== "manual")?.key ?? "manual";
          const placementChoice = placementByGap[pk] ?? defaultPlacement;
          const status = g.resume_status ?? "not_addressed";
          const isDealbreaker = !!g.dealbreaker;
          const gapBorder = isDealbreaker
            ? "border-rose-300 bg-rose-100/50 ring-1 ring-rose-300"
            : status === "not_addressed"
              ? "border-rose-200 bg-rose-50/40"
              : status === "partially_addressed"
              ? "border-amber-200 bg-amber-50/40"
              : "border-slate-200 bg-slate-50/40";
          const severityLabel = isDealbreaker
            ? "Dealbreaker"
            : status === "not_addressed" ? "High" : status === "partially_addressed" ? "Medium" : "Low";
          const severityBadge = isDealbreaker
            ? "bg-rose-200 text-rose-900 font-bold"
            : status === "not_addressed"
              ? "bg-rose-100 text-rose-800"
              : status === "partially_addressed"
              ? "bg-amber-100 text-amber-800"
              : "bg-slate-100 text-slate-700";

          return (
            <li key={gapKey(versionId ?? "v", origIdx)}>
              <details className={`group rounded-lg border ${gapBorder} open:opacity-100`}>
                <summary className="cursor-pointer list-none flex items-start gap-2 p-3 [&::-webkit-details-marker]:hidden">
                  <ChevronRight className="w-4 h-4 shrink-0 mt-0.5 text-on-surface-variant transition-transform group-open:rotate-90" />
                  <div className="min-w-0 flex-1 flex items-start justify-between gap-2 flex-wrap">
                    <p className="font-medium text-on-surface text-sm">{g.jd_requirement}</p>
                    <div className="shrink-0 flex items-center gap-1.5">
                      <span className={`text-[10px] font-medium px-1.5 py-0.5 rounded ${severityBadge}`}>
                        {severityLabel} impact
                      </span>
                      {resolved && (
                      <span className="inline-flex items-center gap-0.5 text-[10px] font-bold px-2 py-0.5 rounded-full bg-emerald-100 text-emerald-800">
                        <Check className="w-3 h-3" /> Done
                      </span>
                      )}
                    </div>
                  </div>
                </summary>
                <div className="px-3 pb-3 pt-0 space-y-2 text-sm border-t border-outline-variant/10">
                  {g.detail && <p className="text-xs text-on-surface-variant pt-2">{g.detail}</p>}
                  {mb?.bullet_text && (
                    <div className="text-xs bg-emerald-50/80 border border-emerald-200 rounded px-2 py-1.5 text-emerald-900">
                      <span className="font-medium">Suggested bullet: </span>
                      {mb.bullet_text}
                    </div>
                  )}

                  {!resolved && placementOptions.length > 0 && (
                    <div className="space-y-1 pt-1">
                      <label className="text-[10px] font-bold text-outline uppercase tracking-wide block">
                        Where should this appear? (company / role on resume)
                      </label>
                      <Select
                        value={placementChoice}
                        onChange={(v) =>
                          setPlacementByGap((prev) => ({ ...prev, [pk]: v }))
                        }
                        options={placementOptions.map((o) => ({ value: o.key, label: o.label }))}
                        size="sm"
                        className="w-full text-xs"
                      />
                      {placementChoice === "manual" && (
                        <div className="grid grid-cols-1 sm:grid-cols-3 gap-2 pt-1">
                          <input
                            type="text"
                            placeholder="Company"
                            value={manualPlacementByGap[origIdx]?.company ?? ""}
                            onChange={(e) =>
                              setManualPlacementByGap((prev) => ({
                                ...prev,
                                [origIdx]: {
                                  company: e.target.value,
                                  title: prev[origIdx]?.title ?? "",
                                  dateRange: prev[origIdx]?.dateRange ?? "",
                                },
                              }))
                            }
                            className="text-xs rounded-lg border border-outline-variant/30 bg-surface-container-low px-2 py-1.5"
                          />
                          <input
                            type="text"
                            placeholder="Job title"
                            value={manualPlacementByGap[origIdx]?.title ?? ""}
                            onChange={(e) =>
                              setManualPlacementByGap((prev) => ({
                                ...prev,
                                [origIdx]: {
                                  company: prev[origIdx]?.company ?? "",
                                  title: e.target.value,
                                  dateRange: prev[origIdx]?.dateRange ?? "",
                                },
                              }))
                            }
                            className="text-xs rounded-lg border border-outline-variant/30 bg-surface-container-low px-2 py-1.5"
                          />
                          <input
                            type="text"
                            placeholder="Dates (e.g. Jan 2020 – Present)"
                            value={manualPlacementByGap[origIdx]?.dateRange ?? ""}
                            onChange={(e) =>
                              setManualPlacementByGap((prev) => ({
                                ...prev,
                                [origIdx]: {
                                  company: prev[origIdx]?.company ?? "",
                                  title: prev[origIdx]?.title ?? "",
                                  dateRange: e.target.value,
                                },
                              }))
                            }
                            className="text-xs rounded-lg border border-outline-variant/30 bg-surface-container-low px-2 py-1.5 sm:col-span-1"
                          />
                        </div>
                      )}
                    </div>
                  )}

                  {!resolved && (
                    <div className="flex flex-wrap gap-2 pt-1">
                      <button
                        type="button"
                        disabled={addBullet.isPending}
                        onClick={async () => {
                          await runAddFromGap(origIdx, mb?.bullet_id, hasSuggestion);
                        }}
                        className="px-3 py-1.5 text-xs font-semibold rounded-lg bg-primary text-white disabled:opacity-50"
                      >
                        {addBullet.isPending
                          ? "Adding…"
                          : hasSuggestion
                            ? "Add to resume"
                            : "Add to resume (saves to bank)"}
                      </button>
                      <button
                        type="button"
                        disabled={addBullet.isPending}
                        onClick={() =>
                          setSkippedGaps((prev) => {
                            const next = new Set(prev);
                            next.add(gapKey(versionId!, origIdx));
                            return next;
                          })
                        }
                        className="px-3 py-1.5 text-xs font-medium rounded-lg border border-outline-variant/40 hover:bg-surface-container"
                      >
                        Skip
                      </button>
                    </div>
                  )}

                  {skipped && !added && (
                    <p className="text-[10px] text-on-surface-variant">Skipped for now.</p>
                  )}

                  <div className="pt-2 border-t border-outline-variant/15 space-y-2">
                    <p className="text-[10px] font-bold text-outline uppercase">Optional AI check</p>
                    <textarea
                      value={draft}
                      onChange={(e) => setVerifyDraftByGap((s) => ({ ...s, [origIdx]: e.target.value }))}
                      placeholder={
                        mb?.bullet_text
                          ? "Optional: override wording for Add to resume, or use for Verify with AI only"
                          : "Enter bullet text (required to add). Same text is used for Verify with AI."
                      }
                      rows={2}
                      className="w-full text-xs rounded-lg border border-outline-variant/30 bg-surface-container-low px-2 py-1.5 resize-y"
                    />
                    <button
                      type="button"
                      disabled={verifyGap.isPending}
                      onClick={async () => {
                        const r = await verifyGap.mutateAsync({
                          gap_index: origIdx,
                          bullet_text: draft.trim() || undefined,
                        });
                        setVerifyResultByGap((s) => ({ ...s, [origIdx]: r }));
                      }}
                      className="inline-flex items-center gap-1 px-3 py-1.5 text-xs font-medium rounded-lg border border-primary/40 text-primary hover:bg-primary/5 disabled:opacity-50"
                    >
                      {verifyGap.isPending ? (
                        <Loader2 className="w-3.5 h-3.5 animate-spin" />
                      ) : (
                        <Sparkles className="w-3.5 h-3.5" />
                      )}
                      Verify with AI
                    </button>
                    {vres && (
                      <div
                        className={`text-xs rounded-lg px-2 py-1.5 ${
                          vres.addressed
                            ? "bg-emerald-50 text-emerald-900 border border-emerald-200"
                            : "bg-amber-50 text-amber-900 border border-amber-200"
                        }`}
                      >
                        <span className="font-medium">
                          {vres.addressed ? "Likely addresses gap" : "May not fully address"}
                        </span>
                        <p className="mt-0.5 text-on-surface-variant">{vres.reason}</p>
                      </div>
                    )}
                  </div>
                </div>
              </details>
            </li>
          );
        })}
      </ul>
    </div>
  );

  const recsList = showRecs && recs.length > 0 && (
    <div>
      {!embedInSplitLayout && (
        <h4 className="text-[10px] font-bold text-outline uppercase tracking-wider mb-2">
          Recommendations
        </h4>
      )}
      <ul className="space-y-2">
        {recs.map((r, j) => {
          const done = consideredRecs.has(j);
          const impact = (r.impact ?? "medium") as string;
          const recBorder =
            impact === "high"
              ? "border-rose-200 bg-rose-50/40"
              : impact === "medium"
              ? "border-amber-200 bg-amber-50/40"
              : "border-emerald-200 bg-emerald-50/40";
          return (
            <li key={`rec-${j}`}>
              <details className={`group rounded-lg border ${recBorder} open:opacity-100`}>
                <summary className="cursor-pointer list-none flex items-start gap-2 p-3 [&::-webkit-details-marker]:hidden">
                  <ChevronRight className="w-4 h-4 shrink-0 mt-0.5 text-on-surface-variant transition-transform group-open:rotate-90" />
                  <div className="min-w-0 flex-1 flex items-start justify-between gap-2 flex-wrap">
                    <p className="font-medium text-on-surface text-sm">{r.action}</p>
                    <div className="shrink-0 flex items-center gap-1.5">
                      <span
                        className={`text-[10px] font-medium px-1.5 py-0.5 rounded ${
                          impact === "high"
                            ? "bg-rose-100 text-rose-800"
                            : impact === "medium"
                            ? "bg-amber-100 text-amber-800"
                            : "bg-emerald-100 text-emerald-800"
                        }`}
                      >
                        {impact} impact
                      </span>
                      {done && (
                        <span className="text-[10px] font-bold px-2 py-0.5 rounded-full bg-emerald-100 text-emerald-800">
                          Considered
                        </span>
                      )}
                    </div>
                  </div>
                </summary>
                <div className="px-3 pb-3 pt-0 border-t border-outline-variant/10 space-y-2 text-sm">
                  {r.reason && <p className="text-xs text-on-surface-variant pt-2">{r.reason}</p>}
                  {!done && (
                    <button
                      type="button"
                      onClick={() =>
                        setConsideredRecs((prev) => {
                          const next = new Set(prev);
                          next.add(j);
                          return next;
                        })
                      }
                      className="mt-1 px-3 py-1 text-xs font-medium rounded-lg border border-outline-variant/40 hover:bg-surface-container"
                    >
                      Mark considered
                    </button>
                  )}
                </div>
              </details>
            </li>
          );
        })}
      </ul>
    </div>
  );

  const introAndProgress = (
    <>
      {!embedInSplitLayout && column === "all" && (
        <div className="p-3 rounded-lg bg-surface-container/80 border border-outline-variant/20 text-xs text-on-surface-variant space-y-2">
          <p className="font-medium text-on-surface flex items-center gap-2">
            <ListChecks className="w-4 h-4 text-primary" />
            Address HR gaps
          </p>
          <p>
            Work through each gap: add a suggested or your own bullet (pick company/role), verify with AI
            (optional), or skip. Your text can be added manually and is saved to the bullet bank when there is
            no suggestion. Mark recommendations as considered when you&apos;ve reviewed them.
          </p>
          {totalItems > 0 && (
            <p className="text-on-surface font-semibold">
              Progress: {doneCount} / {totalItems}
            </p>
          )}
        </div>
      )}
      {embedInSplitLayout && column === "all" && totalItems > 0 && (
        <p className="text-sm text-on-surface font-semibold">
          Progress: {doneCount} / {totalItems}
        </p>
      )}
    </>
  );

  if (embedInSplitLayout && column === "gaps-only") {
    return (
      <div className="rounded-2xl border border-outline-variant/20 bg-surface-container-low/50 overflow-hidden">
        <button
          type="button"
          className="w-full flex items-center justify-between gap-2 px-4 py-3 text-left hover:bg-surface-container-low/80"
          onClick={() => setIssuesSectionOpen((o) => !o)}
          aria-expanded={issuesSectionOpen}
        >
          <span className="text-sm font-bold text-on-surface">
            Issues · {doneGaps} / {rawGaps.length} addressed or skipped
          </span>
          {issuesSectionOpen ? (
            <ChevronUp className="w-5 h-5 text-outline shrink-0" />
          ) : (
            <ChevronDown className="w-5 h-5 text-outline shrink-0" />
          )}
        </button>
        {issuesSectionOpen && (
          <div className="px-4 pb-4 pt-2 border-t border-outline-variant/15">{gapsList}</div>
        )}
      </div>
    );
  }

  if (embedInSplitLayout && column === "recommendations-only") {
    return (
      <div className="rounded-2xl border border-outline-variant/20 bg-surface-container-low/50 overflow-hidden">
        <button
          type="button"
          className="w-full flex items-center justify-between gap-2 px-4 py-3 text-left hover:bg-surface-container-low/80"
          onClick={() => setActionsSectionOpen((o) => !o)}
          aria-expanded={actionsSectionOpen}
        >
          <span className="text-sm font-bold text-on-surface">
            Action &amp; recommendations · {doneRecs} / {recs.length} considered
          </span>
          {actionsSectionOpen ? (
            <ChevronUp className="w-5 h-5 text-outline shrink-0" />
          ) : (
            <ChevronDown className="w-5 h-5 text-outline shrink-0" />
          )}
        </button>
        {actionsSectionOpen && (
          <div className="px-4 pb-4 pt-2 border-t border-outline-variant/15">{recsList}</div>
        )}
      </div>
    );
  }

  return (
    <div className="space-y-4">
      {introAndProgress}
      {gapsList}
      {recsList}
    </div>
  );
}
