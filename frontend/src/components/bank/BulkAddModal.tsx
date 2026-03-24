import { useState } from "react";
import { useMutation } from "@tanstack/react-query";
import toast from "react-hot-toast";
import { bulletBankApi } from "@/api";
import { Loader2 } from "lucide-react";
import { useBulletBank } from "@/hooks/useBulletBank";
import { useCompaniesAndPositions } from "@/hooks/useCompaniesAndPositions";
import { toDateRangeString } from "@/utils/dateHelpers";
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

export default function BulkAddModal({ onClose, onSuccess }: Props) {
  const { data: bullets = [] } = useBulletBank();
  const { companies, positionsByCompany } = useCompaniesAndPositions(bullets);

  const [companyPosition, setCompanyPosition] = useState<CompanyPositionValue>(INITIAL_CP);
  const [bulletLines, setBulletLines] = useState("");

  const bulkAdd = useMutation({
    mutationFn: () => {
      const cp = companyPosition;
      const company = cp.company.trim();
      const jobTitle = cp.jobTitle.trim();
      if (!company || !jobTitle) throw new Error("Company and position required");
      return bulletBankApi.bulkAdd({
        company,
        job_title: jobTitle,
        date_range: toDateRangeString(cp.dateRange) || null,
        bullet_lines: bulletLines.split("\n").map((l) => l.trim()).filter(Boolean),
      });
    },
    onSuccess: (data) => {
      toast.success(`Added ${data.count} bullets`);
      onSuccess();
    },
    onError: (e: Error) => toast.error(e.message),
  });

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    const lines = bulletLines.split("\n").map((l) => l.trim()).filter(Boolean);
    const cp = companyPosition;
    const needsDates = cp.positionMode === "new" || !positionsByCompany.get(cp.company)?.length;
    const hasStartYear = cp.dateRange.startYear !== "" && cp.dateRange.startYear != null;
    if (!cp.company.trim() || !cp.jobTitle.trim() || lines.length === 0) {
      toast.error("Select company, position, and add at least one bullet.");
      return;
    }
    if (needsDates && !hasStartYear) {
      toast.error("Start date (year) is required");
      return;
    }
    bulkAdd.mutate();
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40" onClick={onClose}>
      <div
        className="bg-white rounded-2xl shadow-xl w-full max-w-md mx-4 p-6 max-h-[90vh] overflow-y-auto"
        onClick={(e) => e.stopPropagation()}
      >
        <h3 className="font-headline text-lg font-bold text-on-surface mb-1">
          Bulk Add Bullets
        </h3>
        <p className="text-xs text-on-surface-variant mb-4">
          Select company and position, then add multiple bullets (one per line). All bullets share the same company, role, and date range.
        </p>
        <form onSubmit={handleSubmit} className="space-y-4">
          <CompanyPositionSelector
            companies={companies}
            positionsByCompany={positionsByCompany}
            value={companyPosition}
            onChange={setCompanyPosition}
          />
          <div>
            <label className="block text-[10px] font-bold text-outline uppercase tracking-wider mb-1">
              Bullets (one per line) *
            </label>
            <textarea
              value={bulletLines}
              onChange={(e) => setBulletLines(e.target.value)}
              placeholder={"Led team of 5 to ship features.\nReduced churn by 15% through UX improvements.\n..."}
              rows={6}
              className="w-full bg-surface-container-low border-none rounded-xl px-4 py-3 text-sm resize-y"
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
              disabled={bulkAdd.isPending}
              className="px-4 py-2 bg-primary text-white rounded-xl font-medium disabled:opacity-50 flex items-center gap-2"
            >
              {bulkAdd.isPending ? (
                <>
                  <Loader2 className="w-4 h-4 animate-spin" />
                  Adding…
                </>
              ) : (
                "Add to Bank"
              )}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
