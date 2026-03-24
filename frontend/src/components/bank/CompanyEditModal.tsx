import { useState } from "react";
import toast from "react-hot-toast";
import { useBulkUpdateRole } from "@/hooks/useBulletBank";

interface Props {
  companyName: string;
  bulletIds: string[];
  onSuccess: () => void;
  onCancel: () => void;
}

export default function CompanyEditModal({
  companyName,
  bulletIds,
  onSuccess,
  onCancel,
}: Props) {
  const [company, setCompany] = useState(companyName);

  const bulkUpdate = useBulkUpdateRole();

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    const trim = company.trim();
    if (!trim) {
      toast.error("Company name is required");
      return;
    }
    await bulkUpdate.mutateAsync({ bullet_ids: bulletIds, company: trim });
    onSuccess();
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/40"
      onClick={onCancel}
    >
      <div
        className="bg-surface-container-lowest rounded-2xl p-6 max-w-md w-full mx-4 shadow-xl"
        onClick={(e) => e.stopPropagation()}
      >
        <h2 className="font-headline text-xl font-bold mb-4">Edit Company Name</h2>
        <p className="text-sm text-on-surface-variant mb-4">
          Updates the company name for {bulletIds.length} bullet{bulletIds.length !== 1 ? "s" : ""}.
        </p>
        <form onSubmit={handleSubmit}>
          <label className="block text-[10px] font-bold text-outline uppercase tracking-wider mb-1">
            Company <span className="text-error">*</span>
          </label>
          <input
            type="text"
            value={company}
            onChange={(e) => setCompany(e.target.value)}
            placeholder="e.g. Acme Inc"
            className="w-full bg-surface-container-low border-none rounded-xl px-4 py-3 text-sm focus:ring-2 focus:ring-primary/40 mb-4"
          />
          <div className="flex gap-2">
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
