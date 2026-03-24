import { applicationsApi } from "@/api";

/** Fire-and-forget analytics for decision-layer tuning; failures are ignored. */
export function recordFeedbackEvent(data: {
  event_type: string;
  payload?: Record<string, unknown>;
}): void {
  void applicationsApi.recordFeedback(data).catch(() => {});
}
