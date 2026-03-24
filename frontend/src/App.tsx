import { useEffect } from "react";
import { Routes, Route, Navigate } from "react-router-dom";
import { useProfile } from "@/hooks/useProfile";
import { useOperationStore } from "@/stores/operationStore";
import AppShell from "@/components/layout/AppShell";
import { ErrorBoundary } from "@/components/common/ErrorBoundary";
import Dashboard from "@/components/dashboard/Dashboard";
import BulletBankPage from "@/components/bank/BulletBankPage";
import SkillsBankPage from "@/components/bank/SkillsBankPage";
import SettingsPage from "@/components/settings/SettingsPage";
import ApplicationWorkspaceLayout from "@/components/application/ApplicationWorkspaceLayout";
import ApplicationRecommendationsPage from "@/components/application/ApplicationRecommendationsPage";
import ApplicationHRReviewPage from "@/components/application/ApplicationHRReviewPage";
import ApplicationExportPreviewPage from "@/components/application/ApplicationExportPreviewPage";
import QAGeneratorPage from "@/components/application/QAGeneratorPage";

function App() {
  const { isLoading, isError } = useProfile();

  useEffect(() => {
    useOperationStore.getState().removeStale();
  }, []);

  if (isLoading && !isError) {
    return (
      <div className="min-h-screen bg-surface flex items-center justify-center">
        <div className="animate-spin h-8 w-8 border-4 border-primary border-t-transparent rounded-full" />
      </div>
    );
  }

  return (
    <AppShell>
      <Routes>
        <Route path="/" element={<Dashboard />} />
        <Route path="/bullet-bank" element={<BulletBankPage />} />
        <Route path="/skills-bank" element={<SkillsBankPage />} />
        <Route path="/settings" element={<SettingsPage />} />
        <Route
          path="/applications/:applicationId"
          element={
            <ErrorBoundary>
              <ApplicationWorkspaceLayout />
            </ErrorBoundary>
          }
        >
          <Route index element={<ApplicationRecommendationsPage />} />
          <Route path="hr-review" element={<ApplicationHRReviewPage />} />
          <Route path="preview" element={<ApplicationExportPreviewPage />} />
          <Route path="qa" element={<QAGeneratorPage />} />
          <Route path="gaps" element={<Navigate to="../hr-review" replace />} />
        </Route>
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </AppShell>
  );
}

export default App;
