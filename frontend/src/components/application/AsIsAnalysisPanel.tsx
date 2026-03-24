import { useMemo, useState } from "react";
import { ChevronDown, ChevronRight } from "lucide-react";
import { useApplicationVersion, useATSScore } from "@/hooks/useApplications";
import ATSScore from "./ATSScore";
import BulletTextDiff from "./BulletTextDiff";
import {
  bulletTailoringChanged,
  bulletTailoringFormattingOnly,
  summarizeTailoringStats,
} from "@/utils/bulletTailoring";
import type { SelectedBullet } from "@/types";

interface Props {
  appId: string;
  versionId: string;
}

export default function AsIsAnalysisPanel({ appId, versionId }: Props) {
  const { data: version } = useApplicationVersion(appId, versionId);
  const { data: atsTailored } = useATSScore(appId, versionId, true, "tailored");
  const { data: atsAsIs } = useATSScore(appId, versionId, true, "as_is");
  const [openId, setOpenId] = useState<string | null>(null);

  const bullets = version?.selected_bullets ?? [];
  const stats = useMemo(() => summarizeTailoringStats(bullets), [bullets]);
  const tailoredBullets = useMemo(
    () => bullets.filter((b) => bulletTailoringChanged(b)),
    [bullets]
  );

  const toggleOpen = (id: string) => {
    setOpenId((prev) => (prev === id ? null : id));
  };

  if (bullets.length === 0) {
    return <p className="text-sm text-on-surface-variant">No bullets in this version.</p>;
  }

  return (
    <div className="space-y-5">
      <section className="rounded-xl border border-outline-variant/20 bg-surface-container-low/50 p-3 space-y-2">
        <h4 className="text-[10px] font-bold text-outline uppercase tracking-wider">Summary</h4>
        <p className="text-sm text-on-surface">
          <span className="font-semibold">{stats.asIs}</span> of{" "}
          <span className="font-semibold">{stats.total}</span> bullets unchanged from bank (
          <span className="text-on-surface-variant">as-is</span>),{" "}
          <span className="font-semibold">{stats.tailored}</span> tailored for this role.
        </p>
      </section>

      <section className="rounded-xl border border-outline-variant/20 bg-surface-container-low/50 p-3 space-y-3">
        <h4 className="text-[10px] font-bold text-outline uppercase tracking-wider">
          Keyword coverage (ATS)
        </h4>
        <p className="text-xs text-on-surface-variant">
          Same summary + competencies; experience text uses bank wording only vs your tailored wording.
        </p>
        <div className="grid grid-cols-2 gap-3 items-start">
          <div className="space-y-1">
            <p className="text-[10px] font-bold text-outline uppercase">As-is bullets</p>
            {atsAsIs != null ? (
              <ATSScore score={atsAsIs.score} size="sm" />
            ) : (
              <p className="text-xs text-on-surface-variant">…</p>
            )}
          </div>
          <div className="space-y-1">
            <p className="text-[10px] font-bold text-outline uppercase">Tailored</p>
            {atsTailored != null ? (
              <ATSScore score={atsTailored.score} size="sm" />
            ) : (
              <p className="text-xs text-on-surface-variant">…</p>
            )}
          </div>
        </div>
        {atsAsIs != null && atsTailored != null && atsTailored.score !== atsAsIs.score && (
          <p className="text-xs text-on-surface">
            Δ ATS:{" "}
            <span className={atsTailored.score >= atsAsIs.score ? "text-emerald-700" : "text-amber-800"}>
              {atsTailored.score > atsAsIs.score ? "+" : ""}
              {atsTailored.score - atsAsIs.score}
            </span>{" "}
            vs bank-only wording
          </p>
        )}
      </section>

      <section>
        <h4 className="text-[10px] font-bold text-outline uppercase tracking-wider mb-2">
          Tailored bullets ({tailoredBullets.length})
        </h4>
        {tailoredBullets.length === 0 ? (
          <p className="text-sm text-on-surface-variant">All recommended bullets match bank text.</p>
        ) : (
          <ul className="space-y-2">
            {tailoredBullets.map((b) => (
              <TailoredRow
                key={b.selected_bullet_id}
                b={b}
                expanded={openId === b.selected_bullet_id}
                onToggle={() => toggleOpen(b.selected_bullet_id)}
              />
            ))}
          </ul>
        )}
      </section>

      <p className="text-[10px] text-outline leading-relaxed">
        HR review always reflects your current draft (tailored + summary). Run HR review from the sidebar
        when you are ready.
      </p>
    </div>
  );
}

function TailoredRow({
  b,
  expanded,
  onToggle,
}: {
  b: SelectedBullet;
  expanded: boolean;
  onToggle: () => void;
}) {
  const preview = (b.rewritten_text || "").slice(0, 120);
  const suffix = (b.rewritten_text || "").length > 120 ? "…" : "";
  return (
    <li className="rounded-lg border border-outline-variant/20 overflow-hidden bg-surface-container-low/30">
      <button
        type="button"
        onClick={onToggle}
        className="w-full flex items-start gap-2 px-3 py-2 text-left hover:bg-surface-container-low/80"
      >
        {expanded ? (
          <ChevronDown className="w-4 h-4 shrink-0 text-outline mt-0.5" />
        ) : (
          <ChevronRight className="w-4 h-4 shrink-0 text-outline mt-0.5" />
        )}
        <div className="min-w-0 flex-1">
          <p className="text-xs font-medium text-on-surface truncate">
            {b.role_company} · {b.role_title}
          </p>
          <p className="text-[11px] text-on-surface-variant line-clamp-2 mt-0.5">
            {preview}
            {suffix}
          </p>
        </div>
      </button>
      {expanded && (
        <div className="px-3 pb-3 pt-0 border-t border-outline-variant/10">
          {bulletTailoringFormattingOnly(b) ? (
            <p className="text-xs text-on-surface-variant">
              Only formatting differs (e.g. bold); wording matches the bank.
            </p>
          ) : (
            <BulletTextDiff originalText={b.original_text} revisedText={b.rewritten_text} />
          )}
        </div>
      )}
    </li>
  );
}
