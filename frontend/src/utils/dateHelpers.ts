/** Month names for display and form selects. */
export const MONTHS = [
  { value: 1, label: "Jan" },
  { value: 2, label: "Feb" },
  { value: 3, label: "Mar" },
  { value: 4, label: "Apr" },
  { value: 5, label: "May" },
  { value: 6, label: "Jun" },
  { value: 7, label: "Jul" },
  { value: 8, label: "Aug" },
  { value: 9, label: "Sep" },
  { value: 10, label: "Oct" },
  { value: 11, label: "Nov" },
  { value: 12, label: "Dec" },
];

/** Format month+year to display string e.g. "Jan 2020". */
export function formatMonthYear(month: number | null, year: number | null): string {
  if (year == null) return "";
  const m = MONTHS.find((x) => x.value === month);
  return m ? `${m.label} ${year}` : String(year);
}

/** Build date_range string for bulk add API e.g. "Jan 2020 – Present" or "Jan 2020 – Dec 2024". */
export function toDateRangeString(value: {
  startMonth: number | "";
  startYear: number | "";
  endMonth: number | "";
  endYear: number | "";
  endPresent: boolean;
}): string | null {
  const start = formatMonthYear(
    value.startMonth === "" ? null : value.startMonth,
    value.startYear === "" ? null : value.startYear
  );
  const end = value.endPresent
    ? "Present"
    : formatMonthYear(
        value.endMonth === "" ? null : value.endMonth,
        value.endYear === "" ? null : value.endYear
      );
  if (!start && !end) return null;
  if (!start) return end;
  if (!end) return start;
  return `${start} – ${end}`;
}

/** Sort key for date_range string. Higher = more recent. Use with sort(key=..., reverse=true). */
export function dateRangeSortKey(dateRange: string | null | undefined): number {
  const t = (dateRange || "").trim();
  if (!t) return 0;
  let part = t;
  for (const sep of ["–", "-", "—", " to "]) {
    if (t.includes(sep)) {
      const [, end] = t.split(sep, 2);
      part = (end || "").trim() || t;
      break;
    }
  }
  if (/present|current|now/i.test(part)) return 999912;
  const yearMatch = part.match(/\b(19|20)\d{2}\b/);
  const year = yearMatch ? parseInt(yearMatch[0], 10) : 0;
  const months = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"];
  const lower = part.toLowerCase();
  let month = 12;
  for (let i = 0; i < 12; i++) {
    if (lower.includes(months[i])) {
      month = i + 1;
      break;
    }
  }
  return year * 100 + month;
}

/** Parse "Jan 2020" or "2020" into { month, year }. */
/** Min–max years across date_range strings for an "Early Careers (YYYY–YYYY)" heading. */
export function earlyCareersYearLabel(dateRanges: (string | null | undefined)[]): string | null {
  const years: number[] = [];
  const now = new Date().getFullYear();
  for (const dr of dateRanges) {
    const t = (dr || "").trim();
    if (!t) continue;
    if (/present|current|now/i.test(t)) years.push(now);
    const matches = t.matchAll(/\b(19|20)\d{2}\b/g);
    for (const m of matches) years.push(parseInt(m[0], 10));
  }
  if (years.length === 0) return null;
  const lo = Math.min(...years);
  const hi = Math.max(...years);
  return lo === hi ? String(lo) : `${lo}–${hi}`;
}

export function parseMonthYear(s: string | null | undefined): { month: number | null; year: number | null } {
  const t = (s || "").trim();
  if (!t) return { month: null, year: null };
  const yearMatch = t.match(/\b(19|20)\d{2}\b/);
  const year = yearMatch ? parseInt(yearMatch[0], 10) : null;
  const monthNames = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"];
  const lower = t.toLowerCase();
  let month: number | null = null;
  for (let i = 0; i < 12; i++) {
    if (lower.includes(monthNames[i])) {
      month = i + 1;
      break;
    }
  }
  return { month, year };
}
