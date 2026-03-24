export interface BulletCheckResult {
  selected_bullet_id: string;
  status: "pass" | "fail";
  severity?: "high" | "medium" | "low" | null;
  reasoning?: string | null;
  flag_reason?: string | null;
  rule_violated?: string | null;
}

export interface NLIResult {
  selected_bullet_id: string;
  entailment_score: number;
  confidence_level: "high" | "low_confidence" | "likely_drift";
}

export interface CombinedFlag {
  selected_bullet_id: string;
  llm_status: string;
  nli_score: number | null;
  severity: "high" | "medium" | "low";
  action_required: boolean;
  flag_reason?: string;
}

export interface RepresentationFlag {
  type: string;
  severity: "low" | "medium" | "high";
  description: string;
}

export interface CheckerResponse {
  llm_results: BulletCheckResult[];
  nli_results: NLIResult[];
  combined_flags: CombinedFlag[];
  representation_flags?: RepresentationFlag[];
  summary_results: Record<string, unknown>[];
  competency_results: Record<string, unknown>[];
  overall_pass: boolean;
}
