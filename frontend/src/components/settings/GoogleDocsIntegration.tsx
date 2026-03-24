import { useEffect, useMemo, useState } from "react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { useSearchParams } from "react-router-dom";
import { Cloud, Copy, Link2, Unplug } from "lucide-react";
import toast from "react-hot-toast";
import { exportApi } from "@/api";
import { useProfile, useUpdateProfile } from "@/hooks/useProfile";

const PREVIEW_COMPANY = "Acme Corp";
const PREVIEW_ROLE = "Product Manager";

/** Mirrors backend placeholder resolution for preview (sample company/role). */
function previewDocTitleTemplate(template: string, fullName: string | undefined): string {
  const parts = (fullName || "").trim().split(/\s+/).filter(Boolean);
  const firstLast = parts.map((p) => p.toUpperCase()).join("_");
  const first = parts[0] || "";
  const last = parts.slice(1).join(" ") || "";
  let out = template
    .replace(/<FirstName_LastName>/g, firstLast)
    .replace(/<JobRole>/g, PREVIEW_ROLE)
    .replace(/<JOB_ROLE>/g, PREVIEW_ROLE)
    .replace(/<Company>/g, PREVIEW_COMPANY)
    .replace(/<First>/g, first)
    .replace(/<Last>/g, last);
  out = out.replace(/[:"/\\|?*\x00-\x1f]/g, "").trim();
  return out.slice(0, 200);
}

export default function GoogleDocsIntegration() {
  const qc = useQueryClient();
  const [searchParams, setSearchParams] = useSearchParams();

  const { data: profile } = useProfile();
  const updateProfile = useUpdateProfile();
  const [templateDraft, setTemplateDraft] = useState("");

  useEffect(() => {
    setTemplateDraft(profile?.export_doc_title_template ?? "");
  }, [profile?.export_doc_title_template]);

  const previewTitle = useMemo(() => {
    const t = templateDraft.trim();
    if (!t) {
      return `Resume — ${PREVIEW_COMPANY} — ${PREVIEW_ROLE} (default; real title uses each application’s company and role)`;
    }
    const resolved = previewDocTitleTemplate(t, profile?.full_name);
    return resolved || `Resume — ${PREVIEW_COMPANY} — ${PREVIEW_ROLE} (default if empty after placeholders)`;
  }, [templateDraft, profile?.full_name]);

  const { data: status, refetch, isLoading } = useQuery({
    queryKey: ["googleAuthStatus"],
    queryFn: () => exportApi.getGoogleAuthStatus(),
  });

  const connectMutation = useMutation({
    mutationFn: () => exportApi.getGoogleAuthUrl(),
    onSuccess: ({ authorization_url }) => {
      window.open(authorization_url, "_blank", "noopener,noreferrer");
      toast("Complete sign-in in the new tab, then return here.", { icon: "🔗" });
    },
    onError: (e: Error) => toast.error(e.message),
  });

  const disconnectMutation = useMutation({
    mutationFn: () => exportApi.disconnectGoogle(),
    onSuccess: () => {
      toast.success("Google disconnected");
      void qc.invalidateQueries({ queryKey: ["googleAuthStatus"] });
    },
    onError: (e: Error) => toast.error(e.message),
  });

  useEffect(() => {
    const g = searchParams.get("google_auth");
    if (!g) return;
    if (g === "success") {
      toast.success("Google account connected for resume export");
    } else {
      const reason = searchParams.get("reason") || g;
      const detail = searchParams.get("message");
      const decoded = detail ? decodeURIComponent(detail.replace(/\+/g, " ")) : "";
      toast.error(
        decoded
          ? `Google connection issue: ${reason} — ${decoded}`
          : `Google connection issue: ${reason}`
      );
    }
    setSearchParams({}, { replace: true });
    void refetch();
  }, [searchParams, setSearchParams, refetch]);

  return (
    <div className="space-y-6 max-w-2xl">
      <div>
        <h2 className="font-headline text-xl font-bold flex items-center gap-2">
          <Cloud className="w-6 h-6" aria-hidden />
          Google Docs export
        </h2>
        <p className="text-sm text-on-surface-variant mt-1">
          Connect your Google account so <strong>Write resume to Google Docs</strong> can create documents on your
          Drive. ResumeForge runs locally; only OAuth tokens and API calls go to Google.
        </p>
      </div>

      <div className="bg-surface-container-low rounded-2xl p-4 space-y-4">
        {isLoading ? (
          <p className="text-sm text-outline">Checking connection…</p>
        ) : (
          <>
            <div className="rounded-xl bg-amber-500/10 border border-amber-600/30 dark:border-amber-500/40 p-3 space-y-2">
              <p className="text-xs font-bold text-amber-900 dark:text-amber-200 uppercase tracking-wider">
                Fix “redirect_uri_mismatch”
              </p>
              <p className="text-sm text-on-surface">
                In Google Cloud Console → <strong>APIs &amp; Services</strong> → <strong>Credentials</strong> → your{" "}
                <strong>OAuth 2.0 Client ID</strong> (type <strong>Web application</strong>) →{" "}
                <strong>Authorized redirect URIs</strong>, add this <strong>exact</strong> URL (no extra slash, same
                host/port as your API):
              </p>
              <div className="flex flex-wrap items-center gap-2">
                <code className="text-xs sm:text-sm break-all flex-1 min-w-0 bg-surface-container-lowest px-2 py-1.5 rounded-lg border border-outline-variant/30">
                  {status?.oauth_redirect_uri ?? "—"}
                </code>
                <button
                  type="button"
                  onClick={() => {
                    const u = status?.oauth_redirect_uri;
                    if (!u) return;
                    void navigator.clipboard.writeText(u).then(
                      () => toast.success("Redirect URI copied"),
                      () => toast.error("Could not copy")
                    );
                  }}
                  className="shrink-0 inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-surface-container font-medium text-sm hover:bg-surface-container-high"
                >
                  <Copy className="w-3.5 h-3.5" aria-hidden />
                  Copy
                </button>
              </div>
              <p className="text-xs text-on-surface-variant">
                <code className="text-[10px]">localhost</code> and <code className="text-[10px]">127.0.0.1</code> are
                different — add both in Google if needed, and set{" "}
                <code className="text-[10px]">GOOGLE_OAUTH_REDIRECT_URI</code> in <code className="text-[10px]">.env</code>{" "}
                to match the one you use, then restart the backend.
              </p>
              <p className="text-xs text-on-surface-variant">
                Path must include <code className="text-[10px]">/api/</code>:{" "}
                <code className="text-[10px]">.../api/auth/google/callback</code>. If Google ever sends you to{" "}
                <code className="text-[10px]">.../auth/google/callback</code> (no <code className="text-[10px]">/api</code>
                ), put <strong>that exact URL</strong> in <code className="text-[10px]">.env</code> and in Google Cloud —
                otherwise you get <code className="text-[10px]">404 Not Found</code> or{" "}
                <code className="text-[10px]">invalid_grant</code>.
              </p>
              {status?.oauth_client_id ? (
                <div className="pt-2 border-t border-amber-600/20">
                  <p className="text-xs font-semibold text-on-surface mb-1">OAuth Client ID (from credentials.json)</p>
                  <p className="text-xs text-on-surface-variant mb-1">
                    In Google Cloud → Credentials, open the <strong>same</strong> OAuth 2.0 client row whose Client ID
                    matches this value. If you edited a different client, you will still get{" "}
                    <code className="text-[10px]">redirect_uri_mismatch</code>.
                  </p>
                  <code className="text-[10px] sm:text-xs break-all block bg-surface-container-lowest px-2 py-1.5 rounded-lg">
                    {status.oauth_client_id}
                  </code>
                </div>
              ) : (
                <p className="text-xs text-amber-800 dark:text-amber-200 pt-2 border-t border-amber-600/20">
                  If <code className="text-[10px]">credentials.json</code> is not a <strong>Web application</strong> client
                  (Desktop/installed), Google will show <code className="text-[10px]">redirect_uri_mismatch</code>. Create
                  a <strong>Web application</strong> OAuth client, add the redirect URIs, download the new JSON, replace{" "}
                  <code className="text-[10px]">backend/data/credentials.json</code>, restart the backend.
                </p>
              )}
            </div>

            <div className="flex flex-wrap items-center gap-3">
              <span
                className={`text-xs font-bold uppercase tracking-wider px-2 py-1 rounded-lg ${
                  status?.connected
                    ? "bg-green-500/15 text-green-800 dark:text-green-300"
                    : "bg-outline-variant/20 text-outline"
                }`}
              >
                {status?.connected ? "Connected" : "Not connected"}
              </span>
              {!status?.credentials_file_present && (
                <span className="text-xs text-amber-700 dark:text-amber-300">
                  credentials.json missing on server — see setup guide
                </span>
              )}
            </div>

            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                onClick={() => connectMutation.mutate()}
                disabled={!status?.credentials_file_present || connectMutation.isPending}
                className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-primary text-white font-semibold text-sm disabled:opacity-50"
              >
                <Link2 className="w-4 h-4" aria-hidden />
                Connect Google account
              </button>
              <button
                type="button"
                onClick={() => disconnectMutation.mutate()}
                disabled={!status?.connected || disconnectMutation.isPending}
                className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-surface-container font-medium text-sm disabled:opacity-50"
              >
                <Unplug className="w-4 h-4" aria-hidden />
                Disconnect
              </button>
            </div>

            {profile ? (
              <div className="pt-4 border-t border-outline-variant/20 space-y-3">
                <div>
                  <p className="text-xs font-bold text-outline uppercase tracking-wider mb-1">
                    Document title template
                  </p>
                  <p className="text-xs text-on-surface-variant mb-2">
                    How new Google Docs are named on your Drive.{" "}
                    <code className="text-[10px]">&lt;JobRole&gt;</code> and{" "}
                    <code className="text-[10px]">&lt;Company&gt;</code> come from the{" "}
                    <strong>application</strong> you export from. Leave empty for the default title.
                  </p>
                  <input
                    type="text"
                    maxLength={256}
                    value={templateDraft}
                    onChange={(e) => setTemplateDraft(e.target.value)}
                    placeholder="e.g. <FirstName_LastName>_Resume (<JobRole>)"
                    className="w-full bg-surface-container-lowest border border-outline-variant/25 rounded-xl px-3 py-2 text-sm font-mono"
                    disabled={updateProfile.isPending}
                    aria-label="Google Doc title template"
                  />
                  <p className="mt-2 text-[10px] text-on-surface-variant font-mono break-all">
                    Placeholders:{" "}
                    <code>&lt;FirstName_LastName&gt;</code> <code>&lt;JobRole&gt;</code>{" "}
                    <code>&lt;JOB_ROLE&gt;</code> <code>&lt;Company&gt;</code> <code>&lt;First&gt;</code>{" "}
                    <code>&lt;Last&gt;</code>
                  </p>
                  <p className="mt-2 text-xs text-on-surface">
                    <span className="text-outline font-semibold">Preview:</span>{" "}
                    <span className="font-medium break-all">{previewTitle}</span>
                  </p>
                  <div className="flex flex-wrap gap-2 mt-3">
                    <button
                      type="button"
                      onClick={() =>
                        updateProfile.mutate({
                          export_doc_title_template: templateDraft.trim() || null,
                        })
                      }
                      disabled={
                        updateProfile.isPending ||
                        (templateDraft.trim() || "") === (profile.export_doc_title_template ?? "").trim()
                      }
                      className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-primary text-white font-semibold text-sm disabled:opacity-50"
                    >
                      Save title template
                    </button>
                    <button
                      type="button"
                      onClick={() => setTemplateDraft("")}
                      className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-surface-container font-medium text-sm disabled:opacity-50"
                      disabled={updateProfile.isPending}
                    >
                      Clear field
                    </button>
                  </div>
                </div>
              </div>
            ) : (
              <p className="text-xs text-on-surface-variant pt-2 border-t border-outline-variant/20">
                Complete your profile first to set a document title template.
              </p>
            )}
          </>
        )}
      </div>

      <div className="prose prose-sm dark:prose-invert max-w-none text-on-surface-variant">
        <h3 className="text-base font-bold text-on-surface">Quick setup</h3>
        <ol className="list-decimal pl-5 space-y-1 text-sm">
          <li>Create a Google Cloud project and enable the Google Docs API and Google Drive API.</li>
          <li>
            Create an OAuth <strong>Web application</strong> client; paste the <strong>exact</strong> redirect URI from
            the yellow box above into <strong>Authorized redirect URIs</strong>.
          </li>
          <li>Download the client JSON and save it as <code className="text-xs">backend/data/credentials.json</code>.</li>
          <li>Restart the backend, then click <strong>Connect Google account</strong> above.</li>
        </ol>
        <p className="text-sm mt-2">
          Full step-by-step instructions: <code className="text-xs">GOOGLE_DOCS_EXPORT_SETUP.md</code> in the project
          root.
        </p>
      </div>
    </div>
  );
}
