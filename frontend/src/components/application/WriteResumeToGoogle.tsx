import { useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { ExternalLink, FileText, Loader2 } from "lucide-react";
import toast from "react-hot-toast";
import { exportApi } from "@/api";
import { Select } from "@/components/common/Select";
import { useApplicationVersion } from "@/hooks/useApplications";

interface Props {
  appId: string;
  versionId: string;
  disabled?: boolean;
}

/**
 * Google Docs export only. Assembly rules (On resume per company / Early Careers) live in CoachingEditor.
 */
export default function WriteResumeToGoogle({ appId, versionId, disabled }: Props) {
  const qc = useQueryClient();
  const { data: version } = useApplicationVersion(appId, versionId);
  const hasBullets = (version?.selected_bullets?.length ?? 0) > 0;
  const [skillsMode, setSkillsMode] = useState("keep");

  const mutation = useMutation({
    mutationFn: () => exportApi.exportToDocs(appId, versionId, { skillsMode }),
    onSuccess: (data) => {
      toast.success("Resume created in Google Docs");
      void qc.invalidateQueries({ queryKey: ["applications", appId, "versions", versionId] });
      void qc.invalidateQueries({ queryKey: ["applications", appId, "versions"] });
      window.open(data.doc_url, "_blank", "noopener,noreferrer");
    },
    onError: (e: Error) => toast.error(e.message),
  });

  return (
    <div className="mb-5 rounded-2xl border border-outline-variant/25 bg-surface-container-low/50 p-4 md:p-5 shadow-sm">
      <div className="flex flex-col gap-4 sm:flex-row sm:flex-wrap sm:items-center sm:justify-between sm:gap-4">
        <div>
          <h2 className="text-[10px] font-bold text-outline uppercase tracking-wider">Google Docs</h2>
          <p className="text-xs text-on-surface-variant mt-1 max-w-xl leading-relaxed">
            Creates a new document from the current version. Which companies appear on the file is set under{" "}
            <span className="font-medium text-on-surface">Recommended bullets</span> (On resume per company) and the
            Early Careers header.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <label className="flex items-center gap-1.5 text-xs text-on-surface-variant">
            <span className="whitespace-nowrap">Skills:</span>
            <Select
              value={skillsMode}
              onChange={setSkillsMode}
              disabled={disabled}
              options={[
                { value: "keep", label: "Keep from template" },
                { value: "fill", label: "Generate with AI" },
                { value: "skip", label: "Remove section" },
              ]}
              size="sm"
              className="min-w-[10rem]"
            />
          </label>
          <button
            type="button"
            disabled={disabled || !hasBullets || mutation.isPending}
            onClick={() => mutation.mutate()}
            className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-primary text-white font-semibold text-sm disabled:opacity-50 disabled:cursor-not-allowed hover:opacity-95"
          >
            {mutation.isPending ? (
              <Loader2 className="w-4 h-4 animate-spin shrink-0" aria-hidden />
            ) : (
              <FileText className="w-4 h-4 shrink-0" aria-hidden />
            )}
            Write resume to Google Docs
          </button>
          {version?.export_doc_url ? (
            <a
              href={version.export_doc_url}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-1 text-sm font-medium text-primary hover:underline"
            >
              <ExternalLink className="w-3.5 h-3.5" aria-hidden />
              Open last export
            </a>
          ) : null}
        </div>
      </div>
    </div>
  );
}
