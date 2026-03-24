import { useMemo, useState } from "react";
import { useApplicationVersion, useATSScore, useSaveVersion } from "@/hooks/useApplications";
import { useBulletBank } from "@/hooks/useBulletBank";
import { useProfile } from "@/hooks/useProfile";
import ATSScore from "./ATSScore";
import RichTextDisplay from "./RichTextDisplay";
import BulletOverLimitModal from "./BulletOverLimitModal";
import { Minus, Plus } from "lucide-react";
import type { SelectedBullet, RelevanceRanking } from "@/types";
import { summarizeTailoringStats } from "@/utils/bulletTailoring";
import { normalizeUserRichText } from "@/utils/richText";
import { recordFeedbackEvent } from "@/utils/feedback";

interface Props {
  appId: string;
  versionId: string | null;
  onVersionSaved?: (versionId: string) => void;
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

export default function CuratePanel({ appId, versionId, onVersionSaved }: Props) {
  const { data: version } = useApplicationVersion(appId, versionId ?? undefined);
  const { data: bullets = [] } = useBulletBank();
  const { data: profile } = useProfile();
  const [overLimitAdd, setOverLimitAdd] = useState<{
    rr: RelevanceRanking & { bullet?: (typeof bullets)[0] };
    currentCount: number;
    maxPerRole: number;
  } | null>(null);
  const { data: atsResult } = useATSScore(appId, versionId ?? "", !!versionId);
  const saveVersion = useSaveVersion(appId);

  const { selected, available } = useMemo(() => {
    if (!version) return { selected: [] as SelectedBullet[], available: [] as Array<RelevanceRanking & { bullet?: typeof bullets[0] }> };
    const selectedIds = new Set(version.selected_bullets.map((b) => b.source_bullet_id));
    const bulletMap = new Map(bullets.map((b) => [b.bullet_id, b]));
    const rankings = version.relevance_rankings ?? [];
    const available = rankings
      .filter((r) => !selectedIds.has(r.bullet_id))
      .map((r) => ({ ...r, bullet: bulletMap.get(r.bullet_id) }))
      .filter((r) => r.bullet)
      .sort((a, b) => (b.relevance_score ?? 0) - (a.relevance_score ?? 0));
    return { selected: version.selected_bullets, available };
  }, [version, bullets]);

  const tailoringSummary = useMemo(() => summarizeTailoringStats(selected), [selected]);

  const buildSavePayload = (newSelected: SelectedBullet[]) => ({
    summary_text: version?.summary_text ?? "",
    selected_bullets: newSelected.map((b, i) => ({
      source_bullet_id: b.source_bullet_id,
      role_company: b.role_company,
      role_title: b.role_title,
      date_range: b.date_range ?? null,
      original_text: b.original_text,
      rewritten_text: b.rewritten_text,
      display_mode: b.display_mode ?? "expanded",
      relevance_score: b.relevance_score ?? undefined,
      sort_order: i,
    })),
    competencies: version?.competencies ?? [],
    role_display_modes: version?.role_display_modes ?? {},
    condensed_lines: version?.condensed_lines ?? {},
  });

  const handleRemove = async (sb: SelectedBullet) => {
    const next = selected.filter((b) => b.selected_bullet_id !== sb.selected_bullet_id);
    const res = await saveVersion.mutateAsync(buildSavePayload(next));
    recordFeedbackEvent({
      event_type: "bullet_removed",
      payload: {
        application_id: appId,
        version_id: res.version_id,
        selected_bullet_id: sb.selected_bullet_id,
        source_bullet_id: sb.source_bullet_id,
      },
    });
    onVersionSaved?.(res.version_id);
  };

  const maxBulletsPerRole = profile?.max_bullets_per_role ?? 5;
  const minBulletsPerRole = profile?.min_bullets_per_role ?? 3;

  const underMinRoleNotes = useMemo(() => {
    if (!version) return [] as string[];
    const bankById = new Map(bullets.map((b) => [b.bullet_id, b]));
    const notes: string[] = [];
    const byRole = new Map<string, SelectedBullet[]>();
    for (const b of selected) {
      const k = `${b.role_company}\0${b.role_title}`;
      if (!byRole.has(k)) byRole.set(k, []);
      byRole.get(k)!.push(b);
    }
    for (const [k, rbs] of byRole) {
      const co = k.split("\0")[0] ?? "";
      if (version.role_display_modes?.[co] === "condensed") continue;
      const expanded = rbs.filter((x) => (x.display_mode ?? "expanded") !== "condensed");
      if (expanded.length === 0) continue;
      const expandedNonEarly = expanded.filter(
        (x) => bankById.get(x.source_bullet_id)?.early_career !== true
      );
      if (expandedNonEarly.length === 0) continue;
      if (expandedNonEarly.length < minBulletsPerRole) {
        const ti = k.split("\0")[1] ?? "Role";
        notes.push(
          `${ti} at ${co}: ${expandedNonEarly.length} expanded bullet(s); profile suggests at least ${minBulletsPerRole}.`
        );
      }
    }
    return notes;
  }, [version, selected, minBulletsPerRole, bullets]);

  const performAdd = async (rr: RelevanceRanking & { bullet?: (typeof bullets)[0] }) => {
    const b = rr.bullet;
    if (!b) return;
    const dr = formatDateRange(b);
    const bankHtml = normalizeUserRichText(b.bullet_text);
    const newItem: SelectedBullet = {
      selected_bullet_id: `temp_${b.bullet_id}`,
      source_bullet_id: b.bullet_id,
      role_company: b.company,
      role_title: b.job_title,
      date_range: dr,
      original_text: bankHtml,
      rewritten_text: bankHtml,
      display_mode: "expanded",
      relevance_score: rr.relevance_score,
      matched_jd_requirements: [],
    };
    const next = [...selected, newItem];
    const res = await saveVersion.mutateAsync(buildSavePayload(next));
    recordFeedbackEvent({
      event_type: "bullet_added_from_bank",
      payload: {
        application_id: appId,
        version_id: res.version_id,
        source_bullet_id: b.bullet_id,
      },
    });
    onVersionSaved?.(res.version_id);
  };

  const requestAdd = (rr: RelevanceRanking & { bullet?: (typeof bullets)[0] }) => {
    const b = rr.bullet;
    if (!b) return;
    const n = selected.filter((x) => x.role_company === b.company && x.role_title === b.job_title).length;
    if (n >= maxBulletsPerRole) {
      setOverLimitAdd({ rr, currentCount: n, maxPerRole: maxBulletsPerRole });
      return;
    }
    void performAdd(rr);
  };

  if (!versionId) {
    return (
      <p className="text-sm text-on-surface-variant">Generate recommendations first.</p>
    );
  }

  const score = atsResult?.score ?? version?.ats_score ?? null;
  const missing = atsResult?.missing_keywords ?? [];
  const isLoading = saveVersion.isPending;

  return (
    <div className="space-y-4">
      {score != null && (
        <div>
          <h4 className="text-[10px] font-bold text-outline uppercase mb-2">ATS Score</h4>
          <ATSScore score={score} />
        </div>
      )}
      {missing.length > 0 && (
        <div>
          <h4 className="text-[10px] font-bold text-outline uppercase mb-2">Missing Keywords</h4>
          <div className="flex flex-wrap gap-1">
            {missing.map((kw) => (
              <span key={kw} className="px-2 py-0.5 bg-rose-50 text-rose-600 text-xs rounded">
                {kw}
              </span>
            ))}
          </div>
        </div>
      )}

      <p className="text-[11px] text-on-surface-variant rounded-lg bg-surface-container-low px-3 py-2 border border-outline-variant/10">
        <span className="font-semibold text-on-surface">Tailoring impact:</span>{" "}
        <strong>{tailoringSummary.tailored}</strong> selected bullet
        {tailoringSummary.tailored !== 1 ? "s" : ""} rewritten for this JD,{" "}
        <strong>{tailoringSummary.asIs}</strong> unchanged from bank.
      </p>

      {underMinRoleNotes.length > 0 && (
        <div className="text-xs bg-amber-50 border border-amber-200 text-amber-950 rounded-lg px-3 py-2 space-y-1">
          <p className="font-semibold">Below minimum bullets (expanded roles)</p>
          {underMinRoleNotes.map((line, i) => (
            <p key={i}>{line}</p>
          ))}
        </div>
      )}

      <div>
        <h4 className="text-[10px] font-bold text-outline uppercase mb-2">Selected Bullets</h4>
        <ul className="space-y-2 text-sm">
          {selected.map((b) => (
            <li key={b.selected_bullet_id} className="p-2 bg-primary/5 border border-primary/20 rounded-lg flex items-start justify-between gap-2">
              <div className="min-w-0 flex-1">
                <span className="text-outline text-[10px]">{b.role_company} · {b.role_title}</span>
                <div className="mt-0.5 truncate">
                  <RichTextDisplay html={b.rewritten_text} />
                </div>
                {b.relevance_score != null && (
                  <div className="mt-1 h-1.5 bg-outline-variant/20 rounded-full overflow-hidden">
                    <div
                      className="h-full bg-primary rounded-full"
                      style={{ width: `${relevanceToPercent(b.relevance_score)}%` }}
                    />
                  </div>
                )}
              </div>
              <button
                type="button"
                onClick={() => handleRemove(b)}
                disabled={isLoading}
                className="shrink-0 p-1.5 text-rose-600 hover:bg-rose-50 rounded"
                title="Remove"
              >
                <Minus className="w-4 h-4" />
              </button>
            </li>
          ))}
        </ul>
      </div>

      {available.length > 0 && (
        <div>
          <h4 className="text-[10px] font-bold text-outline uppercase mb-2">Available to add (by relevance)</h4>
          <ul className="space-y-2 text-sm max-h-64 overflow-y-auto">
            {available.slice(0, 30).map((rr) => (
              <li key={rr.bullet_id} className="p-2 bg-surface-container rounded-lg flex items-start justify-between gap-2">
                <div className="min-w-0 flex-1">
                  {rr.bullet && (
                    <>
                      <span className="text-outline text-[10px]">{rr.bullet.company} · {rr.bullet.job_title}</span>
                      <div className="mt-0.5 truncate">
                        <RichTextDisplay html={rr.bullet.bullet_text} />
                      </div>
                    </>
                  )}
                  <div className="mt-1 h-1.5 bg-outline-variant/20 rounded-full overflow-hidden">
                    <div
                      className="h-full bg-primary/70 rounded-full"
                      style={{ width: `${relevanceToPercent(rr.relevance_score)}%` }}
                    />
                  </div>
                </div>
                <button
                  type="button"
                  onClick={() => requestAdd(rr)}
                  disabled={isLoading}
                  className="shrink-0 p-1.5 text-primary hover:bg-primary/10 rounded"
                  title="Add"
                >
                  <Plus className="w-4 h-4" />
                </button>
              </li>
            ))}
          </ul>
        </div>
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
