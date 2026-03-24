import { useState, useMemo } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { Plus, Upload, Download, ListPlus } from "lucide-react";
import { useBulletBank, useImportBullets } from "@/hooks/useBulletBank";
import toast from "react-hot-toast";
import { bulletBankApi } from "@/api";
import BulletTable from "./BulletTable";
import BulletForm from "./BulletForm";
import ImportModal from "./ImportModal";
import BulkAddModal from "./BulkAddModal";
import QuickAddBulletModal from "@/components/application/QuickAddBulletModal";
import { Select } from "@/components/common/Select";
import { PageLoadingSkeleton } from "@/components/common/Skeleton";
import { bulletsToCsv } from "@/utils/bulletBankDisplay";

export default function BulletBankPage() {
  const qc = useQueryClient();
  const { data: bullets = [], isLoading } = useBulletBank();
  const importBullets = useImportBullets();
  const [search, setSearch] = useState("");
  const [earlyCareerOnly, setEarlyCareerOnly] = useState(false);
  const [addOpen, setAddOpen] = useState(false);
  const [importOpen, setImportOpen] = useState(false);
  const [bulkAddOpen, setBulkAddOpen] = useState(false);
  const [quickAddOpen, setQuickAddOpen] = useState(false);
  const [editingId, setEditingId] = useState<string | null>(null);

  const filtered = useMemo(() => {
    let list = bullets;
    if (search.trim()) {
      const q = search.toLowerCase();
      list = list.filter(
        (b) =>
          b.company.toLowerCase().includes(q) ||
          b.job_title.toLowerCase().includes(q) ||
          b.bullet_text.toLowerCase().includes(q)
      );
    }
    if (earlyCareerOnly) list = list.filter((b) => b.early_career);
    return list;
  }, [bullets, search, earlyCareerOnly]);

  const handleDownloadTemplate = async () => {
    try {
      const blob = await bulletBankApi.downloadTemplate();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = "bullet-bank-template.csv";
      a.click();
      URL.revokeObjectURL(url);
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "Failed to download template");
    }
  };

  const handleExportBank = () => {
    if (bullets.length === 0) {
      toast.error("Nothing to export");
      return;
    }
    const csv = bulletsToCsv(bullets);
    const blob = new Blob([csv], { type: "text/csv;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    const stamp = new Date().toISOString().slice(0, 10);
    a.download = `bullet-bank-export-${stamp}.csv`;
    a.click();
    URL.revokeObjectURL(url);
    toast.success(`Exported ${bullets.length} bullets`);
  };

  if (isLoading) {
    return <PageLoadingSkeleton />;
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <h1 className="font-headline text-2xl font-bold text-on-surface">
          Bullet Bank
        </h1>
        <div className="flex items-center gap-2">
          <input
            type="search"
            placeholder="Search bullets..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="bg-surface-container-low border-none rounded-xl px-4 py-2 text-sm w-64"
          />
          <Select
            value={earlyCareerOnly ? "early" : "all"}
            onChange={(v) => setEarlyCareerOnly(v === "early")}
            options={[
              { value: "all", label: "All roles" },
              { value: "early", label: "Early career only" },
            ]}
            size="sm"
            className="w-auto"
          />
          <button
            type="button"
            onClick={handleExportBank}
            disabled={bullets.length === 0}
            className="px-4 py-2 bg-surface-container-low rounded-xl flex items-center gap-2 text-sm hover:bg-surface-container transition-colors disabled:opacity-50 disabled:pointer-events-none"
            title="Download entire bank as CSV (same columns as import)"
          >
            <Download className="w-4 h-4" />
            Export all
          </button>
          <button
            onClick={() => setImportOpen(true)}
            className="px-4 py-2 bg-surface-container-low rounded-xl flex items-center gap-2 text-sm hover:bg-surface-container transition-colors"
          >
            <Upload className="w-4 h-4" />
            Import CSV
          </button>
          <button
            onClick={() => setQuickAddOpen(true)}
            className="px-4 py-2 bg-surface-container-low rounded-xl flex items-center gap-2 text-sm hover:bg-surface-container transition-colors"
            title="Add a single bullet quickly"
          >
            <Plus className="w-4 h-4" />
            Quick Add
          </button>
          <button
            onClick={() => setBulkAddOpen(true)}
            className="px-4 py-2 bg-surface-container-low rounded-xl flex items-center gap-2 text-sm hover:bg-surface-container transition-colors"
            title="Paste multiple bullets with shared company/title"
          >
            <ListPlus className="w-4 h-4" />
            Bulk Add
          </button>
          <button
            onClick={() => setAddOpen(true)}
            className="px-4 py-2 bg-gradient-to-br from-primary to-primary-container text-white rounded-xl font-semibold shadow-cta flex items-center gap-2"
          >
            <Plus className="w-4 h-4" />
            Add Bullet
          </button>
        </div>
      </div>

      {filtered.length === 0 ? (
        <div className="text-center py-16 bg-surface-container-low rounded-2xl">
          <p className="text-on-surface-variant mb-4">
            {search || earlyCareerOnly
              ? "No bullets match your filters."
              : "No bullets in your bank yet."}
          </p>
          {!search && !earlyCareerOnly && (
            <div className="flex justify-center gap-2">
              <button
                onClick={() => setAddOpen(true)}
                className="px-6 py-2.5 bg-primary text-white rounded-xl font-medium"
              >
                Add your first bullet
              </button>
              <button
                onClick={() => setImportOpen(true)}
                className="px-6 py-2.5 bg-surface-container-low text-on-surface rounded-xl font-medium"
              >
                Import from CSV
              </button>
            </div>
          )}
        </div>
      ) : (
        <BulletTable
          bullets={filtered}
          onEdit={(id) => setEditingId(id)}
          onEditDone={() => setEditingId(null)}
          editingId={editingId}
        />
      )}

      {addOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40">
          <div className="bg-surface-container-lowest rounded-2xl p-6 max-w-xl w-full mx-4 max-h-[90vh] overflow-y-auto">
            <h2 className="font-headline text-xl font-bold mb-4">Add Bullet</h2>
            <BulletForm
              onSuccess={() => setAddOpen(false)}
              onCancel={() => setAddOpen(false)}
            />
          </div>
        </div>
      )}

      {importOpen && (
        <ImportModal
          onImport={(file) =>
            importBullets.mutate(file, { onSuccess: () => setImportOpen(false) })
          }
          onClose={() => setImportOpen(false)}
          onDownloadTemplate={handleDownloadTemplate}
          isLoading={importBullets.isPending}
        />
      )}
      {bulkAddOpen && (
        <BulkAddModal
          onClose={() => setBulkAddOpen(false)}
          onSuccess={() => {
            setBulkAddOpen(false);
            qc.invalidateQueries({ queryKey: ["bullet-bank"] });
          }}
        />
      )}
      {quickAddOpen && (
        <QuickAddBulletModal
          onClose={() => setQuickAddOpen(false)}
          onSuccess={() => {
            setQuickAddOpen(false);
            qc.invalidateQueries({ queryKey: ["bullet-bank"] });
          }}
        />
      )}
    </div>
  );
}
