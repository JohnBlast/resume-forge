import { useState, useEffect } from "react";
import toast from "react-hot-toast";
import { useCreateBullet, useUpdateBullet, useBulletBank } from "@/hooks/useBulletBank";
import { useCompaniesAndPositions } from "@/hooks/useCompaniesAndPositions";
import type { BulletBankEntry, BulletBankEntryCreate } from "@/types";
import { parseMonthYear } from "@/utils/dateHelpers";
import CompanyPositionSelector, { type CompanyPositionValue } from "@/components/common/CompanyPositionSelector";

interface Props {
  initial?: BulletBankEntry;
  onSuccess: () => void;
  onCancel: () => void;
}

const emptyCpValue: CompanyPositionValue = {
  company: "",
  companyMode: "select",
  positionKey: "",
  positionMode: "new",
  jobTitle: "",
  dateRange: {
    startMonth: "",
    startYear: "",
    endMonth: "",
    endYear: "",
    endPresent: true,
  },
};

function toCompanyPositionValue(initial: BulletBankEntry | undefined): CompanyPositionValue {
  if (!initial) return emptyCpValue;
  const ps =
    initial.start_month != null || initial.start_year != null
      ? { month: initial.start_month ?? null, year: initial.start_year ?? null }
      : parseMonthYear(initial.date_range_start ?? undefined);
  const pe =
    initial.end_month != null || initial.end_year != null
      ? { month: initial.end_month ?? null, year: initial.end_year ?? null }
      : parseMonthYear(initial.date_range_end ?? undefined);
  return {
    company: initial.company ?? "",
    companyMode: "select",
    positionKey: "",
    positionMode: "new",
    jobTitle: initial.job_title ?? "",
    dateRange: {
      startMonth: ps.month ?? "",
      startYear: ps.year ?? "",
      endMonth: pe.month ?? "",
      endYear: pe.year ?? "",
      endPresent: !initial.date_range_end || /present|current|now/i.test(initial.date_range_end ?? ""),
    },
  };
}

export default function BulletForm({
  initial,
  onSuccess,
  onCancel,
}: Props) {
  const { data: bullets = [] } = useBulletBank();
  const { companies, positionsByCompany } = useCompaniesAndPositions(bullets);

  const [companyPosition, setCompanyPosition] = useState<CompanyPositionValue>(
    toCompanyPositionValue(initial)
  );
  const [bulletText, setBulletText] = useState(initial?.bullet_text ?? "");
  const [earlyCareer, setEarlyCareer] = useState(initial?.early_career ?? false);
  const [city, setCity] = useState(initial?.city ?? "");
  const [country, setCountry] = useState(initial?.country ?? "");
  const [product, setProduct] = useState(initial?.product ?? "");

  useEffect(() => {
    if (initial) {
      setCompanyPosition(toCompanyPositionValue(initial));
      setBulletText(initial.bullet_text ?? "");
      setEarlyCareer(initial.early_career ?? false);
      setCity(initial.city ?? "");
      setCountry(initial.country ?? "");
      setProduct(initial.product ?? "");
    }
  }, [initial?.bullet_id]);

  const createBullet = useCreateBullet();
  const updateBullet = useUpdateBullet();
  const isMutating = createBullet.isPending || updateBullet.isPending;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    const cp = companyPosition;
    const company = cp.company.trim();
    const jobTitle = cp.jobTitle.trim();
    const needsDates = cp.positionMode === "new" || (cp.company && !positionsByCompany.get(cp.company)?.length);
    const hasStartYear = cp.dateRange.startYear !== "" && cp.dateRange.startYear != null;
    const hasStartMonth = cp.dateRange.startMonth !== "" && cp.dateRange.startMonth != null;
    if (!company || !jobTitle || !bulletText.trim()) return;
    if (needsDates && !hasStartYear) {
      toast.error("Start date (year) is required");
      return;
    }
    if (needsDates && !earlyCareer && hasStartYear && !hasStartMonth) {
      toast.error("Start month is required unless you mark Early career");
      return;
    }

    const sm = cp.dateRange.startMonth === "" ? null : cp.dateRange.startMonth;
    const sy = cp.dateRange.startYear === "" ? null : cp.dateRange.startYear;
    const em = cp.dateRange.endPresent ? null : cp.dateRange.endMonth === "" ? null : cp.dateRange.endMonth;
    const ey = cp.dateRange.endPresent ? null : cp.dateRange.endYear === "" ? null : cp.dateRange.endYear;

    const payload = {
      company,
      job_title: jobTitle,
      start_month: sm,
      start_year: sy,
      end_month: em,
      end_year: ey,
      date_range_end: cp.dateRange.endPresent ? "Present" : undefined,
      bullet_text: bulletText.trim(),
      early_career: earlyCareer,
      city: city.trim() || null,
      country: country.trim() || null,
      product: product.trim() || null,
    };

    if (initial) {
      await updateBullet.mutateAsync({
        id: initial.bullet_id,
        data: payload,
      });
    } else {
      await createBullet.mutateAsync(payload as BulletBankEntryCreate);
    }
    onSuccess();
  };

  return (
    <form onSubmit={handleSubmit} className="space-y-4">
      <label className="flex items-center gap-2">
        <input
          type="checkbox"
          checked={earlyCareer}
          onChange={(e) => setEarlyCareer(e.target.checked)}
        />
        <span className="text-sm">Early career</span>
      </label>
      <CompanyPositionSelector
        companies={companies}
        positionsByCompany={positionsByCompany}
        value={companyPosition}
        onChange={setCompanyPosition}
        startMonthOptional={earlyCareer}
      />
      {/* Role metadata: city, country, product */}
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
      <div>
        <label className="block text-[10px] font-bold text-outline uppercase tracking-wider mb-1">
          Bullet Text
        </label>
        <textarea
          value={bulletText}
          onChange={(e) => setBulletText(e.target.value)}
          rows={4}
          className="w-full bg-surface-container-low border-none rounded-xl px-4 py-3 text-sm focus:ring-2 focus:ring-primary/40"
          required
        />
        <p className="text-[10px] font-mono text-outline text-right mt-1">
          {bulletText.length} chars
        </p>
      </div>
      <div className="flex gap-2 pt-4">
        <button
          type="submit"
          disabled={isMutating}
          className="px-6 py-2.5 bg-gradient-to-br from-primary to-primary-container text-white rounded-xl font-semibold shadow-cta disabled:opacity-50"
        >
          {isMutating ? "Saving..." : initial ? "Save" : "Add"}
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
  );
}
