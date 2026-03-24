import { NavLink, useOutletContext, useSearchParams } from "react-router-dom";
import { Select } from "@/components/common/Select";
import type { ApplicationWorkspaceOutletContext } from "./workspaceOutletContext";

const SKILLS_MODES = ["keep", "fill", "skip"] as const;

/**
 * In-app HTML preview of the resume (same payload as Google Docs export).
 * Use the browser Print dialog → Save as PDF when needed.
 */
export default function ApplicationExportPreviewPage() {
  const { app, currentVersionId } = useOutletContext<ApplicationWorkspaceOutletContext>();
  const [searchParams, setSearchParams] = useSearchParams();
  const raw = searchParams.get("skills_mode") ?? "keep";
  const skillsMode = (SKILLS_MODES as readonly string[]).includes(raw) ? raw : "keep";

  if (!currentVersionId) {
    return (
      <p className="text-sm text-on-surface-variant py-8">
        Generate recommendations first to preview this version.
      </p>
    );
  }

  const src = `/api/applications/${app.application_id}/versions/${currentVersionId}/export-preview?skills_mode=${encodeURIComponent(skillsMode)}`;

  return (
    <div className="flex flex-col gap-3 min-h-[calc(100vh-14rem)]">
      {app.include_early_careers === false && (
        <div
          className="rounded-xl border border-amber-200/90 bg-amber-50 px-3 py-2.5 text-xs text-amber-950 leading-relaxed"
          role="status"
        >
          <span className="font-semibold">Early careers are not included on this export.</span> Turn{" "}
          <span className="font-semibold">On resume</span> back on for the Early Careers block under{" "}
          <NavLink
            to={`/applications/${app.application_id}`}
            className="font-medium text-primary hover:underline underline-offset-2"
          >
            Resume Analysis
          </NavLink>
          .
        </div>
      )}
      {(app.resume_excluded_positions ?? []).length > 0 && (
        <div
          className="rounded-xl border border-amber-200/90 bg-amber-50 px-3 py-2.5 text-xs text-amber-950 leading-relaxed"
          role="status"
        >
          <span className="font-semibold">One or more companies are hidden from this export.</span> Use{" "}
          <span className="font-semibold">On resume</span> on each company row under{" "}
          <NavLink
            to={`/applications/${app.application_id}`}
            className="font-medium text-primary hover:underline underline-offset-2"
          >
            Resume Analysis
          </NavLink>
          .
        </div>
      )}
      <div className="flex flex-wrap items-center gap-3">
        <p className="text-xs text-on-surface-variant flex-1 min-w-[12rem]">
          Same content as Google Docs export (match <strong className="text-on-surface">Skills</strong> below to
          the Google Docs option). Use <strong className="text-on-surface">Print</strong> →{" "}
          <strong className="text-on-surface">Save as PDF</strong> from the preview frame’s menu if your browser
          supports it (right-click inside the preview, or focus the frame and press Ctrl/Cmd+P).
        </p>
        <label className="flex items-center gap-1.5 text-xs text-on-surface-variant shrink-0">
          <span className="whitespace-nowrap">Skills:</span>
          <Select
            value={skillsMode}
            onChange={(v) =>
              setSearchParams(
                (prev) => {
                  const p = new URLSearchParams(prev);
                  p.set("skills_mode", v);
                  return p;
                },
                { replace: true }
              )
            }
            options={[
              { value: "keep", label: "Keep from template" },
              { value: "fill", label: "Generate with AI" },
              { value: "skip", label: "Remove section" },
            ]}
            size="sm"
          />
        </label>
      </div>
      <iframe
        key={skillsMode}
        src={src}
        title="Resume export preview"
        className="w-full flex-1 min-h-[65vh] rounded-2xl border border-outline-variant/20 bg-white shadow-sm"
      />
    </div>
  );
}
