export interface HRReportGap {
  jd_requirement: string;
  requirement_type?: string;
  resume_status: string;
  dealbreaker?: boolean;
  detail?: string;
  matching_bank_bullet?: {
    bullet_id: string;
    bullet_text: string;
    relevance_score: number;
  } | null;
}

export interface HRReportRecommendation {
  priority: number;
  action: string;
  exact_instruction?: string;
  affected_section?: string;
  reason?: string;
  target_section?: string;
  impact: "high" | "medium" | "low";
}

export interface HRRegenerationCandidate {
  bullet_id: string;
  bullet_text: string;
  closes_gap: string;
  impact: "high" | "medium";
}

export interface HRReport {
  overall_score: number;
  category_scores: Record<string, number>;
  gaps: HRReportGap[];
  recommendations: HRReportRecommendation[];
  overall_recommendation: "apply_as_is" | "apply_with_revisions" | "significant_gaps";
  recommendation_rationale?: string | null;
  regeneration_candidates?: HRRegenerationCandidate[];
}
