import { useState, useRef } from "react";
import { Upload, FileSpreadsheet, FileText } from "lucide-react";
import { useImportBullets } from "@/hooks/useBulletBank";
import { bulletBankApi } from "@/api";

export default function ImportStep({
  onBack,
  onNext,
}: {
  onBack: () => void;
  onNext: () => void;
}) {
  const [excelFile, setExcelFile] = useState<File | null>(null);
  const [importResult, setImportResult] = useState<{
    imported: number;
    rejected: number;
  } | null>(null);
  const [resumeFile, setResumeFile] = useState<File | null>(null);
  const excelRef = useRef<HTMLInputElement>(null);
  const resumeRef = useRef<HTMLInputElement>(null);

  const importMutation = useImportBullets();

  const handleExcelChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const f = e.target.files?.[0];
    if (f && (f.name.endsWith(".csv") || f.name.endsWith(".xlsx"))) {
      setExcelFile(f);
      setImportResult(null);
    }
  };

  const handleExcelImport = async () => {
    if (!excelFile) return;
    try {
      const r = await importMutation.mutateAsync(excelFile);
      setImportResult({ imported: r.imported_count, rejected: r.rejected_count });
    } catch {
      setImportResult(null);
    }
  };

  const downloadTemplate = async () => {
    const blob = await bulletBankApi.downloadTemplate();
    const url = URL.createObjectURL(blob as unknown as Blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "bullet_bank_template.csv";
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="max-w-2xl space-y-8">
      <h2 className="font-headline text-2xl font-bold text-on-surface">
        Import Bullets
      </h2>

      <div className="p-4 bg-surface-container-low rounded-xl border border-outline-variant/20">
        <p className="text-[10px] font-bold text-outline uppercase tracking-wider mb-1">
          Optional — You can skip
        </p>
        <p className="text-sm text-on-surface-variant">
          Add bullets now or later in Bullet Bank. You need at least one bullet to generate resumes.
        </p>
      </div>

      <div className="grid md:grid-cols-2 gap-6">
        <div className="p-6 bg-surface-container-lowest rounded-2xl border border-outline-variant/20">
          <div className="flex items-center gap-2 mb-4">
            <FileSpreadsheet className="w-5 h-5 text-primary" />
            <h3 className="font-headline font-semibold">Import from Excel/CSV</h3>
          </div>
          <p className="text-sm text-on-surface-variant mb-4">
            Download our template, fill it out, and upload.
          </p>
          <button
            onClick={downloadTemplate}
            className="text-sm text-primary font-medium hover:underline mb-4 block"
          >
            Download template
          </button>
          <input
            ref={excelRef}
            type="file"
            accept=".csv,.xlsx,.xls"
            onChange={handleExcelChange}
            className="hidden"
          />
          <div
            onClick={() => excelRef.current?.click()}
            className="border-2 border-dashed border-outline-variant/40 rounded-2xl p-10 bg-surface hover:bg-surface-container-low transition-colors cursor-pointer text-center"
          >
            <Upload className="w-10 h-10 mx-auto text-outline-variant mb-2" />
            <p className="text-sm text-on-surface-variant">
              {excelFile ? excelFile.name : "Drop CSV or XLSX here"}
            </p>
          </div>
          {excelFile && (
            <button
              onClick={handleExcelImport}
              disabled={importMutation.isPending}
              className="mt-4 w-full py-2 bg-primary text-white rounded-xl font-medium disabled:opacity-50"
            >
              {importMutation.isPending ? "Importing..." : "Import"}
            </button>
          )}
          {importResult && (
            <div className="mt-4 p-4 bg-emerald-50 rounded-xl border border-emerald-200 text-sm">
              Imported {importResult.imported} bullets
              {importResult.rejected > 0 &&
                `, ${importResult.rejected} rejected`}
            </div>
          )}
        </div>

        <div className="p-6 bg-surface-container-lowest rounded-2xl border border-outline-variant/20">
          <div className="flex items-center gap-2 mb-4">
            <FileText className="w-5 h-5 text-primary" />
            <h3 className="font-headline font-semibold">Parse existing resume</h3>
          </div>
          <p className="text-sm text-on-surface-variant mb-4">
            Upload DOCX or PDF. AI will extract bullets for review.
          </p>
          <input
            ref={resumeRef}
            type="file"
            accept=".docx,.pdf"
            onChange={(e) => setResumeFile(e.target.files?.[0] ?? null)}
            className="hidden"
          />
          <div
            onClick={() => resumeRef.current?.click()}
            className="border-2 border-dashed border-outline-variant/40 rounded-2xl p-10 bg-surface hover:bg-surface-container-low transition-colors cursor-pointer text-center"
          >
            <Upload className="w-10 h-10 mx-auto text-outline-variant mb-2" />
            <p className="text-sm text-on-surface-variant">
              {resumeFile ? resumeFile.name : "Drop DOCX or PDF here"}
            </p>
          </div>
          <p className="mt-2 text-xs text-on-surface-variant">
            Resume parsing available in Bullet Bank after onboarding.
          </p>
        </div>
      </div>

      <div className="flex justify-between pt-4">
        <button
          onClick={onBack}
          className="px-4 py-2 hover:bg-surface-container-highest rounded-xl"
        >
          Back
        </button>
        <button
          onClick={onNext}
          className="px-6 py-2.5 bg-gradient-to-br from-primary to-primary-container text-white rounded-xl font-semibold shadow-cta"
        >
          Next
        </button>
      </div>
    </div>
  );
}
