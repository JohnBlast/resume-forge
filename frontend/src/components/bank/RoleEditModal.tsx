import { useState, useEffect } from "react";
import toast from "react-hot-toast";
import { useBulkUpdateRole } from "@/hooks/useBulletBank";
import type { BulletBankEntry } from "@/types";
import type { RoleBulletGroup } from "@/utils/bulletBankDisplay";
import { parseMonthYear } from "@/utils/dateHelpers";
import DateRangeFields, { type DateRangeValue } from "@/components/common/DateRangeFields";

interface Props {
  role: RoleBulletGroup;
  bulletIds: string[];
  onSuccess: () => void;
  onCancel: () => void;
}

function toDateRangeValue(b: BulletBankEntry): DateRangeValue {
  const ps =
    b.start_month != null || b.start_year != null
      ? { month: b.start_month ?? null, year: b.start_year ?? null }
      : parseMonthYear(b.date_range_start ?? undefined);
  const pe =
    b.end_month != null || b.end_year != null
      ? { month: b.end_month ?? null, year: b.end_year ?? null }
      : parseMonthYear(b.date_range_end ?? undefined);
  return {
    startMonth: ps.month ?? "",
    startYear: ps.year ?? "",
    endMonth: pe.month ?? "",
    endYear: pe.year ?? "",
    endPresent: !b.date_range_end || /present|current|now/i.test(b.date_range_end ?? ""),
  };
}

export default function RoleEditModal({
  role,
  bulletIds,
  onSuccess,
  onCancel,
}: Props) {
  const first = role.rows[0];
  const [company, setCompany] = useState(first?.company ?? "");
  const [jobTitle, setJobTitle] = useState(role.jobTitle ?? "");
  const [dateRange, setDateRange] = useState<DateRangeValue>(() =>
    first ? toDateRangeValue(first) : { startMonth: "", startYear: "", endMonth: "", endYear: "", endPresent: true }
  );
  const [city, setCity] = useState(role.city ?? "");
  const [country, setCountry] = useState(role.country ?? "");
  const [product, setProduct] = useState(role.product ?? "");

  useEffect(() => {
    if (first) {
      setCompany(first.company ?? "");
      setJobTitle(first.job_title ?? "");
      setDateRange(toDateRangeValue(first));
      setCity(first.city ?? "");
      setCountry(first.country ?? "");
      setProduct(first.product ?? "");
    }
  }, [first?.bullet_id]);

  const bulkUpdate = useBulkUpdateRole();

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    const companyTrim = company.trim();
    const jobTitleTrim = jobTitle.trim();
    if (!companyTrim || !jobTitleTrim) {
      toast.error("Company and job title are required");
      return;
    }
    const hasStartYear = dateRange.startYear !== "" && dateRange.startYear != null;
    const hasStartMonth = dateRange.startMonth !== "" && dateRange.startMonth != null;
    const monthOptional =
      role.rows.length > 0 && role.rows.every((b) => b.early_career);
    if (!hasStartYear) {
      toast.error("Start date (year) is required");
      return;
    }
    if (!monthOptional && !hasStartMonth) {
      toast.error("Start month is required unless every bullet in this role is Early career");
      return;
    }

    const sm = dateRange.startMonth === "" ? null : dateRange.startMonth;
    const sy = dateRange.startYear === "" ? null : dateRange.startYear;
    const em = dateRange.endPresent ? null : dateRange.endMonth === "" ? null : dateRange.endMonth;
    const ey = dateRange.endPresent ? null : dateRange.endYear === "" ? null : dateRange.endYear;

    await bulkUpdate.mutateAsync({
      bullet_ids: bulletIds,
      company: companyTrim,
      job_title: jobTitleTrim,
      start_month: sm,
      start_year: sy,
      end_month: em,
      end_year: ey,
      date_range_end: dateRange.endPresent ? "Present" : undefined,
      city: city.trim() || null,
      country: country.trim() || null,
      product: product.trim() || null,
    });
    onSuccess();
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/40"
      onClick={onCancel}
    >
      <div
        className="bg-surface-container-lowest rounded-2xl p-6 max-w-xl w-full mx-4 max-h-[90vh] overflow-y-auto shadow-xl"
        onClick={(e) => e.stopPropagation()}
      >
        <h2 className="font-headline text-xl font-bold mb-4">Edit Role</h2>
        <p className="text-sm text-on-surface-variant mb-4">
          Updates company, position, dates, city, country, and product for {bulletIds.length} bullet
          {bulletIds.length !== 1 ? "s" : ""} in this role.
        </p>
        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="block text-[10px] font-bold text-outline uppercase tracking-wider mb-1">
              Company <span className="text-error">*</span>
            </label>
            <input
              type="text"
              value={company}
              onChange={(e) => setCompany(e.target.value)}
              placeholder="e.g. Acme Inc"
              className="w-full bg-surface-container-low border-none rounded-xl px-4 py-3 text-sm focus:ring-2 focus:ring-primary/40"
            />
          </div>
          <div>
            <label className="block text-[10px] font-bold text-outline uppercase tracking-wider mb-1">
              Job Title <span className="text-error">*</span>
            </label>
            <input
              type="text"
              value={jobTitle}
              onChange={(e) => setJobTitle(e.target.value)}
              placeholder="e.g. Product Manager"
              className="w-full bg-surface-container-low border-none rounded-xl px-4 py-3 text-sm focus:ring-2 focus:ring-primary/40"
            />
          </div>
          <DateRangeFields
            value={dateRange}
            onChange={setDateRange}
            startMonthOptional={role.rows.length > 0 && role.rows.every((b) => b.early_career)}
          />
          <div className="grid grid-cols-3 gap-3">
            <div>
              <label className="block text-[10px] font-bold text-outline uppercase tracking-wider mb-1">
                City
              </label>
              <input
                type="text"
                value={city}
                onChange={(e) => setCity(e.target.value)}
                placeholder="e.g. London"
                className="w-full bg-surface-container-low border-none rounded-xl px-4 py-3 text-sm focus:ring-2 focus:ring-primary/40"
              />
            </div>
            <div>
              <label className="block text-[10px] font-bold text-outline uppercase tracking-wider mb-1">
                Country
              </label>
              <input
                type="text"
                value={country}
                onChange={(e) => setCountry(e.target.value)}
                placeholder="e.g. United Kingdom"
                className="w-full bg-surface-container-low border-none rounded-xl px-4 py-3 text-sm focus:ring-2 focus:ring-primary/40"
              />
            </div>
            <div>
              <label className="block text-[10px] font-bold text-outline uppercase tracking-wider mb-1">
                Product
              </label>
              <input
                type="text"
                value={product}
                onChange={(e) => setProduct(e.target.value)}
                placeholder="e.g. AI Recommender"
                className="w-full bg-surface-container-low border-none rounded-xl px-4 py-3 text-sm focus:ring-2 focus:ring-primary/40"
              />
            </div>
          </div>
          <div className="flex gap-2 pt-4">
            <button
              type="submit"
              disabled={bulkUpdate.isPending}
              className="px-6 py-2.5 bg-gradient-to-br from-primary to-primary-container text-white rounded-xl font-semibold shadow-cta disabled:opacity-50"
            >
              {bulkUpdate.isPending ? "Saving..." : "Save"}
            </button>
            <button
              type="button"
              onClick={onCancel}
              className="px-6 py-2.5 bg-surface-container-low rounded-xl font-medium hover:bg-surface-container"
            >
              Cancel
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
