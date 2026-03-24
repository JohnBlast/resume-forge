import { useMemo } from "react";
import type { BulletBankEntry } from "@/types";

export interface Position {
  jobTitle: string;
  dateLabel: string;
  startMonth: number | null;
  startYear: number | null;
  endMonth: number | null;
  endYear: number | null;
  endPresent: boolean;
  city: string | null;
  country: string | null;
  product: string | null;
}

export function useCompaniesAndPositions(bullets: BulletBankEntry[] = []) {
  return useMemo(() => {
    const companies = [...new Set(bullets.map((b) => b.company).filter(Boolean))].sort((a, b) =>
      a.localeCompare(b)
    );

    const byCompany = new Map<string, Position[]>();
    for (const b of bullets) {
      const company = b.company?.trim();
      if (!company) continue;

      const dateLabel = [b.date_range_start, b.date_range_end].filter(Boolean).join(" – ") || "—";
      const key = `${b.job_title}::${dateLabel}`;

      if (!byCompany.has(company)) {
        byCompany.set(company, []);
      }
      const list = byCompany.get(company)!;
      if (!list.some((p) => `${p.jobTitle}::${p.dateLabel}` === key)) {
        list.push({
          jobTitle: b.job_title || "",
          dateLabel,
          startMonth: b.start_month ?? null,
          startYear: b.start_year ?? null,
          endMonth: b.end_month ?? null,
          endYear: b.end_year ?? null,
          endPresent: !b.date_range_end || /present|current|now/i.test(b.date_range_end),
          city: b.city ?? null,
          country: b.country ?? null,
          product: b.product ?? null,
        });
      }
    }

    return { companies, positionsByCompany: byCompany };
  }, [bullets]);
}
