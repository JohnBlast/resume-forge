import { useState, useRef, useEffect, useCallback } from "react";
import { useNavigate } from "react-router-dom";
import { useCreateApplication } from "@/hooks/useApplications";

interface Props {
  onClose: () => void;
}

export default function NewApplicationModal({ onClose }: Props) {
  const [company, setCompany] = useState("");
  const [role, setRole] = useState("");
  const create = useCreateApplication();
  const navigate = useNavigate();
  const companyRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    companyRef.current?.focus();
  }, []);

  const handleEscape = useCallback(
    (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    },
    [onClose]
  );

  useEffect(() => {
    document.addEventListener("keydown", handleEscape);
    return () => document.removeEventListener("keydown", handleEscape);
  }, [handleEscape]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!company.trim() || !role.trim()) return;
    try {
      const app = await create.mutateAsync({
        company_name: company.trim(),
        role_title: role.trim(),
      });
      onClose();
      navigate(`/applications/${app.application_id}`);
    } catch {
      // toast in mutation
    }
  };

  return (
    <div
      className="fixed inset-0 bg-black/40 flex items-center justify-center z-50 p-4"
      onClick={onClose}
    >
      <div
        className="bg-surface-container-lowest rounded-2xl p-6 w-full max-w-md shadow-xl animate-in fade-in zoom-in-95 duration-150"
        onClick={(e) => e.stopPropagation()}
      >
        <h2 className="font-headline text-xl font-bold text-on-surface mb-4">
          New Application
        </h2>
        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="block text-[10px] font-bold text-outline uppercase tracking-wider mb-1">
              Company Name
            </label>
            <input
              ref={companyRef}
              type="text"
              value={company}
              onChange={(e) => setCompany(e.target.value)}
              className="w-full bg-surface-container-low border-none rounded-xl px-4 py-3 text-sm"
              placeholder="Acme Corp"
              required
            />
          </div>
          <div>
            <label className="block text-[10px] font-bold text-outline uppercase tracking-wider mb-1">
              Role Title
            </label>
            <input
              type="text"
              value={role}
              onChange={(e) => setRole(e.target.value)}
              className="w-full bg-surface-container-low border-none rounded-xl px-4 py-3 text-sm"
              placeholder="Product Manager"
              required
            />
          </div>
          <div className="flex gap-2 justify-end pt-4">
            <button
              type="button"
              onClick={onClose}
              className="px-4 py-2 hover:bg-surface-container-highest rounded-xl"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={!company.trim() || !role.trim() || create.isPending}
              className="px-6 py-2.5 bg-gradient-to-br from-primary to-primary-container text-white rounded-xl font-semibold shadow-cta disabled:opacity-50"
            >
              {create.isPending ? "Creating…" : "Create"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
