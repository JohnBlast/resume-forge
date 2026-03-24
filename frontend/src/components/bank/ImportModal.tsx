import { useState, useRef } from "react";
import { Upload, X, CheckCircle } from "lucide-react";

interface Props {
  onImport: (file: File) => void;
  onClose: () => void;
  onDownloadTemplate?: () => void;
  isLoading?: boolean;
}

export default function ImportModal({
  onImport,
  onClose,
  onDownloadTemplate,
  isLoading,
}: Props) {
  const [file, setFile] = useState<File | null>(null);
  const [drag, setDrag] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    setDrag(false);
    const f = e.dataTransfer.files[0];
    if (
      f &&
      (f.name.endsWith(".csv") ||
        f.name.endsWith(".xlsx") ||
        f.name.endsWith(".xls"))
    ) {
      setFile(f);
    }
  };

  const handleSelect = (e: React.ChangeEvent<HTMLInputElement>) => {
    const f = e.target.files?.[0];
    if (f) setFile(f);
  };

  const handleSubmit = () => {
    if (file) onImport(file);
  };

  const handleRemove = () => setFile(null);

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40">
      <div className="bg-surface-container-lowest rounded-2xl p-6 max-w-lg w-full mx-4">
        <div className="flex justify-between items-center mb-4">
          <h2 className="font-headline text-xl font-bold">Import Bullets</h2>
          <button
            onClick={onClose}
            className="p-2 hover:bg-surface-container-low rounded-lg"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {onDownloadTemplate && (
          <button
            type="button"
            onClick={onDownloadTemplate}
            className="text-primary text-sm underline mb-4 block"
          >
            Download CSV template
          </button>
        )}

        {!file ? (
          <div
            onDragOver={(e) => {
              e.preventDefault();
              setDrag(true);
            }}
            onDragLeave={() => setDrag(false)}
            onDrop={handleDrop}
            onClick={() => inputRef.current?.click()}
            className={`border-2 border-dashed rounded-2xl p-10 transition-colors cursor-pointer ${
              drag
                ? "border-primary bg-primary/5"
                : "border-outline-variant/40 bg-surface hover:bg-surface-container-low"
            }`}
          >
            <input
              ref={inputRef}
              type="file"
              accept=".csv,.xlsx,.xls"
              onChange={handleSelect}
              className="hidden"
            />
            <div className="flex flex-col items-center gap-2 text-on-surface-variant">
              <Upload className="w-10 h-10" />
              <p className="text-sm font-medium text-center">
                Drop a CSV file here, or click to browse
              </p>
              <p className="text-xs text-outline text-center">
                .xlsx / .xls spreadsheets also supported
              </p>
            </div>
          </div>
        ) : (
          <div className="p-4 bg-emerald-50 rounded-xl border border-emerald-200 flex items-center justify-between">
            <div className="flex items-center gap-2">
              <CheckCircle className="w-5 h-5 text-emerald-600" />
              <span className="text-sm font-medium">{file.name}</span>
              <span className="text-[10px] text-outline">
                ({(file.size / 1024).toFixed(1)} KB)
              </span>
            </div>
            <button
              onClick={handleRemove}
              className="p-1 hover:bg-emerald-100 rounded"
            >
              <X className="w-4 h-4" />
            </button>
          </div>
        )}

        <div className="flex gap-2 mt-6">
          <button
            onClick={handleSubmit}
            disabled={!file || isLoading}
            className="px-6 py-2.5 bg-gradient-to-br from-primary to-primary-container text-white rounded-xl font-semibold disabled:opacity-50"
          >
            {isLoading ? "Importing..." : "Import"}
          </button>
          <button
            onClick={onClose}
            className="px-6 py-2.5 bg-surface-container-low rounded-xl font-medium"
          >
            Cancel
          </button>
        </div>
      </div>
    </div>
  );
}
