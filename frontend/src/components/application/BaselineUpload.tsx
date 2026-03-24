import { useRef, useState } from "react";
import { Upload, X, FileText, Loader2 } from "lucide-react";
import { useProfile, useUploadProfileBaseline, useDeleteProfileBaseline } from "@/hooks/useProfile";

interface Props {
  disabled?: boolean;
}

export default function BaselineUpload({ disabled }: Props) {
  const fileRef = useRef<HTMLInputElement>(null);
  const { data: profile, isLoading } = useProfile();
  const upload = useUploadProfileBaseline();
  const remove = useDeleteProfileBaseline();
  const [dragOver, setDragOver] = useState(false);

  const hasBaseline = !!(profile?.baseline_original_filename);
  const filename = profile?.baseline_original_filename ?? "";

  const handleFile = (file: File) => {
    const lower = file.name.toLowerCase();
    if (!lower.endsWith(".pdf") && !lower.endsWith(".docx")) return;
    upload.mutate(file);
  };

  const handleChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const f = e.target.files?.[0];
    if (f) handleFile(f);
    e.target.value = "";
  };

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    setDragOver(false);
    const f = e.dataTransfer.files?.[0];
    if (f) handleFile(f);
  };

  if (isLoading) return null;

  if (hasBaseline) {
    return (
      <div className="flex items-center gap-2 px-3 py-2 bg-surface-container-lowest rounded-xl text-sm">
        <FileText className="w-4 h-4 text-primary shrink-0" />
        <span className="truncate flex-1 text-on-surface-variant">{filename}</span>
        <button
          type="button"
          onClick={() => remove.mutate()}
          disabled={disabled || remove.isPending}
          className="p-1 rounded hover:bg-surface-container-high text-outline"
          title="Remove baseline"
        >
          <X className="w-3.5 h-3.5" />
        </button>
      </div>
    );
  }

  return (
    <>
      <input
        ref={fileRef}
        type="file"
        accept=".pdf,.docx"
        className="hidden"
        onChange={handleChange}
      />
      <button
        type="button"
        onClick={() => fileRef.current?.click()}
        onDragOver={(e) => {
          e.preventDefault();
          setDragOver(true);
        }}
        onDragLeave={() => setDragOver(false)}
        onDrop={handleDrop}
        disabled={disabled || upload.isPending}
        className={`w-full flex items-center justify-center gap-2 px-4 py-3 border-2 border-dashed rounded-xl text-sm transition-colors ${
          dragOver
            ? "border-primary bg-primary/5 text-primary"
            : "border-outline-variant/30 text-outline hover:border-outline-variant/50"
        } ${disabled ? "opacity-70 cursor-not-allowed" : "cursor-pointer"}`}
      >
        {upload.isPending ? (
          <>
            <Loader2 className="w-4 h-4 animate-spin" />
            Uploading...
          </>
        ) : (
          <>
            <Upload className="w-4 h-4" />
            Drop your existing resume here or click to browse
          </>
        )}
      </button>
      <p className="text-[10px] text-outline">Accepts .pdf or .docx</p>
    </>
  );
}
