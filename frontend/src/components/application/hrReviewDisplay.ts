/** Shared labels for HR review UI */

export function formatOverallRecommendationLabel(rec: string): string {
  const map: Record<string, string> = {
    apply_as_is: "Apply as-is — Strong fit",
    apply_with_revisions: "Apply with revisions — Minor improvements recommended",
    significant_gaps: "Significant gaps — Major revisions needed",
  };
  return map[rec] ?? rec.replace(/_/g, " ");
}
