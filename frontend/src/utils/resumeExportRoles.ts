import type { ResumeExcludedPosition, SelectedBullet } from "@/types";

/** Distinct (company, job_title) keys for export exclusion, from selected bullets in one UI group. */
export function distinctPositionKeysFromBullets(bullets: SelectedBullet[]): ResumeExcludedPosition[] {
  const m = new Map<string, ResumeExcludedPosition>();
  for (const b of bullets) {
    const company = (b.role_company || "").trim() || "Other";
    const job_title = (b.role_title || "").trim() || "Role";
    const k = `${company}\0${job_title}`;
    if (!m.has(k)) m.set(k, { company, job_title });
  }
  return [...m.values()];
}

function positionExcluded(
  excluded: ResumeExcludedPosition[] | undefined,
  company: string,
  jobTitle: string
): boolean {
  const c = company.trim();
  const t = jobTitle.trim();
  return (excluded ?? []).some(
    (e) => e.company.trim() === c && e.job_title.trim() === t
  );
}

/** Whether every role in the group is on the exported resume, all off, or mixed. */
export function companyResumeExportState(
  excluded: ResumeExcludedPosition[] | undefined,
  positionKeys: ResumeExcludedPosition[]
): "all_on" | "all_off" | "mixed" {
  if (positionKeys.length === 0) return "all_on";
  let on = 0;
  let off = 0;
  for (const p of positionKeys) {
    if (positionExcluded(excluded, p.company, p.job_title)) off++;
    else on++;
  }
  if (off === 0) return "all_on";
  if (on === 0) return "all_off";
  return "mixed";
}

/** Next full list after including or excluding every position key in `keys`. */
export function mergeResumeExcludedForCompany(
  current: ResumeExcludedPosition[] | undefined,
  keys: ResumeExcludedPosition[],
  onResume: boolean
): ResumeExcludedPosition[] {
  const cur = current ?? [];
  if (onResume) {
    const drop = new Set(keys.map((k) => `${k.company.trim()}\0${k.job_title.trim()}`));
    return cur.filter((e) => !drop.has(`${e.company.trim()}\0${e.job_title.trim()}`));
  }
  const next = [...cur];
  const existing = new Set(next.map((e) => `${e.company.trim()}\0${e.job_title.trim()}`));
  for (const k of keys) {
    const kk = `${k.company.trim()}\0${k.job_title.trim()}`;
    if (!existing.has(kk)) {
      next.push(k);
      existing.add(kk);
    }
  }
  return next;
}
