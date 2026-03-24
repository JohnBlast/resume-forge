import { useState } from "react";
import toast from "react-hot-toast";
import { useCreateBullet, useBulletBank } from "@/hooks/useBulletBank";
import { useCompaniesAndPositions } from "@/hooks/useCompaniesAndPositions";
import type { BulletBankEntryCreate } from "@/types";
import CompanyPositionSelector, { type CompanyPositionValue } from "@/components/common/CompanyPositionSelector";

interface Props {
  onClose: () => void;
  onSuccess: () => void;
}

const INITIAL_CP: CompanyPositionValue = {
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

export default function QuickAddBulletModal({ onClose, onSuccess }: Props) {
  const { data: bullets = [] } = useBulletBank();
  const { companies, positionsByCompany } = useCompaniesAndPositions(bullets);

  const [companyPosition, setCompanyPosition] = useState<CompanyPositionValue>(INITIAL_CP);
  const [bulletText, setBulletText] = useState("");

  const createBullet = useCreateBullet();

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    const cp = companyPosition;
    const company = cp.company.trim();
    const jobTitle = cp.jobTitle.trim();
    const needsDates = cp.positionMode === "new" || !positionsByCompany.get(cp.company)?.length;
    const hasStartYear = cp.dateRange.startYear !== "" && cp.dateRange.startYear != null;
    if (!company || !jobTitle || !bulletText.trim()) return;
    if (needsDates && !hasStartYear) {
      toast.error("Start date (year) is required");
      return;
    }

    const sm = cp.dateRange.startMonth === "" ? null : cp.dateRange.startMonth;
    const sy = cp.dateRange.startYear === "" ? null : cp.dateRange.startYear;
    const em = cp.dateRange.endPresent ? null : cp.dateRange.endMonth === "" ? null : cp.dateRange.endMonth;
    const ey = cp.dateRange.endPresent ? null : cp.dateRange.endYear === "" ? null : cp.dateRange.endYear;

    await createBullet.mutateAsync({
      company,
      job_title: jobTitle,
      start_month: sm,
      start_year: sy,
      end_month: em,
      end_year: ey,
      date_range_end: cp.dateRange.endPresent ? "Present" : undefined,
      bullet_text: bulletText.trim(),
      early_career: false,
    } as BulletBankEntryCreate);
    onSuccess();
    onClose();
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40" onClick={onClose}>
      <div
        className="bg-white rounded-2xl shadow-xl w-full max-w-md mx-4 p-6"
        onClick={(e) => e.stopPropagation()}
      >
        <h3 className="font-headline text-lg font-bold text-on-surface mb-4">
          Quick Add Bullet
        </h3>
        <form onSubmit={handleSubmit} className="space-y-4">
          <CompanyPositionSelector
            companies={companies}
            positionsByCompany={positionsByCompany}
            value={companyPosition}
            onChange={setCompanyPosition}
          />
          <div>
            <label className="block text-[10px] font-bold text-outline uppercase tracking-wider mb-1">
              Bullet Text
            </label>
            <textarea
              value={bulletText}
              onChange={(e) => setBulletText(e.target.value)}
              rows={3}
              className="w-full bg-surface-container-low border-none rounded-xl px-4 py-3 text-sm focus:ring-2 focus:ring-primary/40 resize-y"
              required
            />
          </div>
          <div className="flex gap-2 justify-end pt-2">
            <button
              type="button"
              onClick={onClose}
              className="px-4 py-2 text-on-surface-variant hover:bg-surface-container-low rounded-xl"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={createBullet.isPending}
              className="px-4 py-2 bg-primary text-white rounded-xl font-medium disabled:opacity-50"
            >
              {createBullet.isPending ? "Adding..." : "Add to Bank"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
