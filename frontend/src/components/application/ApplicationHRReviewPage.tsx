import { useOutletContext } from "react-router-dom";
import HRReviewDashboard from "./HRReviewDashboard";
import AddressGapsPanel from "./AddressGapsPanel";
import type { ApplicationWorkspaceOutletContext } from "./workspaceOutletContext";

export default function ApplicationHRReviewPage() {
  const { app, currentVersionId, setSelectedVersionId } =
    useOutletContext<ApplicationWorkspaceOutletContext>();

  return (
    <div className="max-w-6xl mx-auto w-full pb-24 space-y-6">
      <HRReviewDashboard appId={app.application_id} versionId={currentVersionId} />

      <div className="space-y-6">
        <AddressGapsPanel
          appId={app.application_id}
          versionId={currentVersionId}
          onVersionChange={(id) => setSelectedVersionId(id)}
          embedInSplitLayout
          column="gaps-only"
        />
        <AddressGapsPanel
          appId={app.application_id}
          versionId={currentVersionId}
          onVersionChange={(id) => setSelectedVersionId(id)}
          embedInSplitLayout
          column="recommendations-only"
        />
      </div>
    </div>
  );
}
