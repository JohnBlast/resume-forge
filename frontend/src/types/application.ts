export type ApplicationStatus = "Preparing" | "Applied" | "Interview" | "Rejected";

/** Export-only: omit this role from print preview, PDF, and Google Docs (matches resolved company/title from the version). */
export interface ResumeExcludedPosition {
  company: string;
  job_title: string;
}

export interface Application {
  application_id: string;
  company_name: string;
  role_title: string;
  status: ApplicationStatus;
  is_archived?: boolean;
  /** When false, early-career bullets are omitted from print preview / PDF / Google Docs only (recommendations UI unchanged). Default true. */
  include_early_careers?: boolean;
  /** Roles hidden from assembled export only; editor recommendations unchanged. */
  resume_excluded_positions?: ResumeExcludedPosition[];
  jd_text?: string | null;
  dynamic_prompt?: string | null;
  company_profile?: string | null;
  latest_hr_score: number | null;
  latest_ats_score: number | null;
  sort_order?: number;
  latest_version_id?: string | null;
  created_at: string;
  updated_at: string;
  status_updated_at?: string | null;
  still_active?: boolean | null;
  /** When true, generation uses the profile baseline resume as reference context. */
  use_baseline_comparison?: boolean;
  /** Last HR review on the profile baseline resume (POST .../review-baseline). */
  baseline_hr_report?: HRReportStored | null;
  /** Full comparison snapshot: baseline + tailored HR/ATS + verdict. Auto-runs after generation. */
  baseline_comparison_snapshot?: BaselineComparisonSnapshot | null;
  /** Which resume the user chose: "tailored" | "baseline" | null (not yet chosen). */
  selected_resume_source?: "tailored" | "baseline" | null;
}

export interface ApplicationCreate {
  company_name: string;
  role_title: string;
}

export type ApplicationUpdate = Partial<
  Omit<
    Application,
    | "application_id"
    | "created_at"
    | "updated_at"
    | "still_active"
    | "baseline_hr_report"
    | "baseline_comparison_snapshot"
  >
>;

export interface SelectedBullet {
  selected_bullet_id: string;
  source_bullet_id: string;
  role_company: string;
  role_title: string;
  role_city?: string | null;
  role_country?: string | null;
  role_product?: string | null;
  date_range?: string | null;
  original_text: string;
  rewritten_text: string;
  relevance_score: number | null;
  display_mode: "expanded" | "condensed";
  matched_jd_requirements: string[];
  checker_status?: "pass" | "fail" | "dismissed" | null;
  checker_flag_reason?: string | null;
  nli_entailment_score?: number | null;
  preserved?: boolean | null;
  /** Server-computed; mirrors bulletTailoringChanged when present */
  tailoring_changed?: boolean | null;
}

export interface CompetencyCategory {
  category: string;
  skills: string[];
  omitted: boolean;
  omission_reason?: string;
}

export interface RelevanceRanking {
  bullet_id: string;
  relevance_score: number;
  selected_by_ai: boolean;
}

export interface ATSResult {
  score: number;
  matched_keywords: string[];
  missing_keywords: string[];
  keyword_locations?: Record<string, string[]> | null;
  keyword_score?: number | null;
  semantic_score?: number | null;
  final_score?: number | null;
}

export interface ExtractedJDRequirements {
  explicit_requirements: string[];
  implicit_requirements: string[];
  key_skills: string[];
  seniority_signals: string[];
  extracted_keywords: string[];
  valued_adjacent_capabilities?: string[];
}

export interface ExtractJdResponse {
  extraction_id: string;
  extracted_jd_requirements: ExtractedJDRequirements;
  source_jd_hash: string;
}

export interface GenerateRequest {
  jd_text: string;
  dynamic_prompt?: string | null;
  company_profile?: string | null;
}

export interface GenerationConfidence {
  data_sufficiency: number;
  jd_clarity: number;
  overall_confidence: number;
}

export interface GenerateResponse {
  version_id: string;
  version_number: number;
  extracted_jd_requirements: ExtractedJDRequirements;
  summary: string;
  selected_bullets: SelectedBullet[];
  competencies: CompetencyCategory[];
  role_display_modes: Record<string, string>;
  condensed_lines: Record<string, string>;
  relevance_rankings: RelevanceRanking[];
  ats_score: ATSResult | null;
  confidence?: GenerationConfidence | null;
  warnings?: string[];
}

export interface VersionSummary {
  version_id: string;
  version_number: number;
  trigger: string;
  created_at: string;
  ats_score: number | null;
  export_doc_url?: string | null;
}

export interface VersionDetail {
  version_id: string;
  version_number: number;
  trigger: string;
  summary_text: string | null;
  competencies: CompetencyCategory[];
  role_display_modes: Record<string, string>;
  condensed_lines: Record<string, string>;
  selected_bullets: SelectedBullet[];
  relevance_rankings: RelevanceRanking[];
  ats_score: number | null;
  created_at: string;
  export_doc_url?: string | null;
  checker_results?: CheckerResultsStored | null;
  hr_report?: HRReportStored | null;
  confidence?: GenerationConfidence | null;
  warnings?: string[];
}

export interface CheckerResultsStored {
  llm_results: Array<{ selected_bullet_id: string; status: string; severity?: string | null; reasoning?: string; flag_reason?: string; rule_violated?: string }>;
  nli_results?: Array<{ selected_bullet_id: string; entailment_score: number; confidence_level: string }>;
  combined_flags?: Array<{ selected_bullet_id: string; llm_status: string; nli_score: number | null; severity: string; action_required: boolean; flag_reason?: string }>;
  overall_pass?: boolean;
}

export interface HRReportGapStored {
  jd_requirement: string;
  resume_status: string;
  dealbreaker?: boolean;
  detail?: string;
  matching_bank_bullet?: {
    bullet_id: string;
    bullet_text: string;
    relevance_score?: number;
  } | null;
}

export interface RegenerationCandidate {
  bullet_id: string;
  bullet_text: string;
  closes_gap: string;
  impact: "high" | "medium";
}

export interface HRReportStored {
  overall_score: number;
  category_scores: Record<string, number>;
  gaps: HRReportGapStored[];
  recommendations: Array<{ priority: number; action: string; reason?: string; impact: string }>;
  overall_recommendation: string;
  recommendation_rationale?: string | null;
  regeneration_candidates?: RegenerationCandidate[];
}

export interface VerifyGapAddressedResponse {
  addressed: boolean;
  reason: string;
}

// --- Baseline comparison types ---

export interface BaselineComparisonATSResult {
  score: number;
  matched_keywords: string[];
  missing_keywords: string[];
  keyword_locations?: Record<string, string[]> | null;
}

export interface BaselineComparisonResumeAnalysis {
  word_count: number;
  char_count: number;
  line_count: number;
}

export interface BaselineComparisonJdRequirementsDelta {
  total: number;
  met_baseline_count: number;
  met_tailored_count: number;
  only_tailored: string[];
  only_baseline: string[];
  neither: string[];
}

export interface BaselineComparisonVerdict {
  verdict: "use_tailored" | "use_baseline" | "close_call";
  summary: string;
  reasons: string[];
}

export interface SuitabilityComparison {
  verdict: "use_tailored" | "use_baseline" | "close_call";
  overall_summary: string;
  tailored_score: number;
  baseline_score: number;
  dimension_comparison: Array<{
    dimension: string;
    winner: "tailored" | "baseline" | "tie";
    explanation: string;
  }>;
  tailored_strengths: string[];
  baseline_strengths: string[];
  critical_differences: string[];
}

/** Snapshot from POST .../baseline-comparison — ATS + resume stats + JD coverage + optional suitability LLM. */
export interface BaselineComparisonSnapshot {
  mode?: "ats_and_coverage" | "ats_and_suitability";
  baseline: {
    ats_result: BaselineComparisonATSResult;
    resume_analysis: BaselineComparisonResumeAnalysis;
  };
  tailored: {
    ats_result: BaselineComparisonATSResult;
    resume_analysis: BaselineComparisonResumeAnalysis;
  };
  delta: {
    ats_score_diff: number;
    new_keywords_matched: string[];
    lost_keywords: string[];
    shared_keywords: string[];
    jd_requirements: BaselineComparisonJdRequirementsDelta;
  };
  verdict: BaselineComparisonVerdict;
  suitability?: SuitabilityComparison | null;
  /** Shown when baseline word count >> tailored (e.g. 2x). */
  length_note?: string;
}

export interface VersionSaveRequest {
  summary_text: string;
  selected_bullets: Array<{
    source_bullet_id: string;
    role_company: string;
    role_title: string;
    date_range?: string | null;
    original_text: string;
    rewritten_text: string;
    display_mode?: string;
    relevance_score?: number | null;
    sort_order?: number;
    preserved?: boolean | null;
  }>;
  competencies: CompetencyCategory[];
  role_display_modes: Record<string, string>;
  condensed_lines: Record<string, string>;
}
