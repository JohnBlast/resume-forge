import type { BulletBankEntry } from "@/types";

/** Match backend: trim + casefold for grouping / company-level sort. */
export function normalizeCompany(name: string): string {
  return name.trim().toLocaleLowerCase();
}

function dateRangeSortKey(dateRange: string | null | undefined): [number, number] {
  if (!dateRange?.trim()) return [0, 0];
  let t = dateRange.trim();
  for (const sep of ["–", "-", "—", " to "]) {
    const idx = t.indexOf(sep);
    if (idx !== -1) {
      const endPart = t.slice(idx + sep.length).trim();
      if (endPart) t = endPart;
      break;
    }
  }
  const tLower = t.toLowerCase();
  if (tLower.includes("present") || tLower.includes("current") || tLower.includes("now")) {
    return [9999, 12];
  }
  const yearMatch = t.match(/\b(19|20)\d{2}\b/);
  const year = yearMatch ? parseInt(yearMatch[0], 10) : 0;
  const months: Record<string, number> = {
    jan: 1,
    feb: 2,
    mar: 3,
    apr: 4,
    may: 5,
    jun: 6,
    jul: 7,
    aug: 8,
    sep: 9,
    oct: 10,
    nov: 11,
    dec: 12,
  };
  let month = 12;
  for (const [abbr, num] of Object.entries(months)) {
    if (tLower.includes(abbr)) {
      month = num;
      break;
    }
  }
  return [year || 0, month];
}

/** Higher (year, month) = more recent; mirrors backend `position_sort_key`. */
export function positionSortKey(b: BulletBankEntry): [number, number] {
  const { start_month, start_year, end_month, end_year, date_range_start, date_range_end } = b;
  if (end_year != null || end_month != null) {
    const y = end_year ?? 0;
    const m =
      end_month != null && end_month >= 1 && end_month <= 12 ? end_month : 12;
    return [y, m];
  }
  if (
    (start_year != null || start_month != null) &&
    end_year == null &&
    end_month == null
  ) {
    const y = start_year ?? 0;
    const m =
      start_month != null && start_month >= 1 && start_month <= 12
        ? start_month
        : 12;
    return [y, m];
  }
  const parts = [date_range_start, date_range_end].filter(Boolean);
  const dr = parts.length ? parts.join(" – ") : null;
  return dateRangeSortKey(dr);
}

function scoreKey(k: [number, number]): number {
  return k[0] * 100 + k[1];
}

/**
 * Companies ordered by most recent role at that company (latest first).
 * Within a company, roles latest-first, then title, then id.
 */
export function sortBulletsForDisplay(bullets: BulletBankEntry[]): BulletBankEntry[] {
  const list = [...bullets];
  const companyBest = new Map<string, [number, number]>();
  for (const b of list) {
    const norm = normalizeCompany(b.company);
    const key = positionSortKey(b);
    const prev = companyBest.get(norm);
    if (!prev || scoreKey(key) > scoreKey(prev)) {
      companyBest.set(norm, key);
    }
  }
  list.sort((a, b) => {
    const na = normalizeCompany(a.company);
    const nb = normalizeCompany(b.company);
    const ca = companyBest.get(na)!;
    const cb = companyBest.get(nb)!;
    const byCompanyRecency = scoreKey(cb) - scoreKey(ca);
    if (byCompanyRecency !== 0) return byCompanyRecency;
    if (na !== nb) return na.localeCompare(nb);
    const byPos = scoreKey(positionSortKey(b)) - scoreKey(positionSortKey(a));
    if (byPos !== 0) return byPos;
    const t = a.job_title.localeCompare(b.job_title);
    if (t !== 0) return t;
    return a.bullet_id.localeCompare(b.bullet_id);
  });
  return list;
}

export type CompanyBulletGroup = {
  /** First row's spelling (stable label for the normalized group). */
  displayCompany: string;
  rows: BulletBankEntry[];
};

/** Assumes `bullets` is already sorted with `sortBulletsForDisplay`. */
export function groupConsecutiveCompanies(
  bullets: BulletBankEntry[]
): CompanyBulletGroup[] {
  const groups: CompanyBulletGroup[] = [];
  for (const b of bullets) {
    const norm = normalizeCompany(b.company);
    const last = groups[groups.length - 1];
    if (last && normalizeCompany(last.displayCompany) === norm) {
      last.rows.push(b);
    } else {
      groups.push({ displayCompany: b.company, rows: [b] });
    }
  }
  return groups;
}

/** Stable key: same title + same dates (string or structured) = one role block. */
export function roleKey(b: BulletBankEntry): string {
  const t = b.job_title.trim().toLowerCase();
  const ds = (b.date_range_start ?? "").trim();
  const de = (b.date_range_end ?? "").trim();
  const sy = b.start_year ?? "";
  const sm = b.start_month ?? "";
  const ey = b.end_year ?? "";
  const em = b.end_month ?? "";
  return `${t}\0${ds}\0${de}\0${sy}\0${sm}\0${ey}\0${em}`;
}

export function formatDateRangeLabel(b: BulletBankEntry): string {
  const start = b.date_range_start?.trim() || "";
  const end = b.date_range_end?.trim() || "";
  if (start && end) return `${start} – ${end}`;
  if (start) return start;
  if (end) return end;
  return "—";
}

export type RoleBulletGroup = {
  roleKey: string;
  /** Display title from first row in this role. */
  jobTitle: string;
  dateRangeLabel: string;
  city: string | null;
  country: string | null;
  product: string | null;
  rows: BulletBankEntry[];
};

/**
 * Split one company's bullets into role blocks (title + dates).
 * Assumes `rows` are already sorted (e.g. latest roles first).
 */
export function groupCompanyRowsIntoRoles(rows: BulletBankEntry[]): RoleBulletGroup[] {
  const out: RoleBulletGroup[] = [];
  for (const b of rows) {
    const key = roleKey(b);
    const last = out[out.length - 1];
    if (last && last.roleKey === key) {
      last.rows.push(b);
    } else {
      out.push({
        roleKey: key,
        jobTitle: b.job_title,
        dateRangeLabel: formatDateRangeLabel(b),
        city: b.city ?? null,
        country: b.country ?? null,
        product: b.product ?? null,
        rows: [b],
      });
    }
  }
  return out;
}

export function buildExportDateRange(b: BulletBankEntry): string {
  const start = (b.date_range_start ?? "").trim();
  const end = (b.date_range_end ?? "").trim();
  if (start && end) return `${start} – ${end}`;
  if (start) return start;
  if (end) return end;
  return "";
}

function escapeCsvCell(s: string): string {
  if (/[\r\n",]/.test(s)) {
    return `"${s.replace(/"/g, '""')}"`;
  }
  return s;
}

/** Import-compatible CSV (Company, Job Title, Date Range, Bullet Text). */
export function bulletsToCsv(bullets: BulletBankEntry[]): string {
  const sorted = sortBulletsForDisplay(bullets);
  const header = "Company,Job Title,Date Range,City,Country,Product,Bullet Text";
  const lines = sorted.map((b) =>
    [
      escapeCsvCell(b.company),
      escapeCsvCell(b.job_title),
      escapeCsvCell(buildExportDateRange(b)),
      escapeCsvCell(b.city ?? ""),
      escapeCsvCell(b.country ?? ""),
      escapeCsvCell(b.product ?? ""),
      escapeCsvCell(b.bullet_text),
    ].join(",")
  );
  return `\uFEFF${header}\n${lines.join("\n")}\n`;
}
