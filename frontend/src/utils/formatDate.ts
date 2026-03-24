/**
 * Format a date as relative time (e.g. "2h ago", "yesterday", "3w ago").
 * Use this for "last activity" or generic timestamps.
 */
export function formatRelativeTime(dateStr: string): string {
  const date = new Date(dateStr);
  const now = new Date();
  const diffMs = now.getTime() - date.getTime();
  const diffSec = Math.floor(diffMs / 1000);
  const diffMin = Math.floor(diffSec / 60);
  const diffHr = Math.floor(diffMin / 60);
  const diffDay = Math.floor(diffHr / 24);
  const diffWeek = Math.floor(diffDay / 7);
  const diffMonth = Math.floor(diffDay / 30);

  if (diffSec < 60) return "just now";
  if (diffMin < 60) return `${diffMin}m ago`;
  if (diffHr < 24) return `${diffHr}h ago`;
  if (diffDay === 1) return "yesterday";
  if (diffDay < 7) return `${diffDay}d ago`;
  if (diffWeek < 4) return `${diffWeek}w ago`;
  if (diffMonth < 12) return `${diffMonth}mo ago`;
  return date.toLocaleDateString();
}

/**
 * Return the timestamp to display for an application card.
 * Uses status_updated_at when status is Applied/Interview/Rejected (for "when applied").
 * Falls back to updated_at otherwise.
 */
export function formatApplicationTime(
  app: { status?: string; status_updated_at?: string | null; updated_at: string }
): string {
  const status = app.status ?? "Preparing";
  const useStatusTime =
    (status === "Applied" || status === "Interview" || status === "Rejected") &&
    app.status_updated_at;
  const dateStr = useStatusTime ? app.status_updated_at! : app.updated_at;
  return formatRelativeTime(dateStr);
}
