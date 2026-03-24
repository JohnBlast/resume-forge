export interface LlmUsageEvent {
  event_id: string;
  trigger: string;
  trigger_label: string;
  provider: string;
  model: string;
  input_tokens: number | null;
  output_tokens: number | null;
  cost_usd: number;
  cost_basis: "api_list_price" | "estimated";
  created_at: string;
}

export interface LlmUsageSummary {
  application_id: string;
  total_calls: number;
  total_cost_usd: number;
  events: LlmUsageEvent[];
  cost_note: string;
}
