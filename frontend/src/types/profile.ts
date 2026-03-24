export interface UserProfile {
  profile_id: string;
  full_name: string;
  location: string | null;
  email: string | null;
  phone: string | null;
  linkedin_url: string | null;
  target_titles: string[];
  target_industries: string[];
  seniority_level: string;
  employment_type: string;
  emphasis_skills: string[];
  exclusions: string[];
  preferred_tone: string;
  max_bullets_per_role: number;
  min_bullets_per_role: number;
  page_limit: number;
  bullet_preserve_threshold?: number | null;
  static_prompt: string | null;
  /** Google Doc title template; null/empty uses legacy "Resume — Company — Role". */
  export_doc_title_template?: string | null;
  qa_tone_source?: "writing_sample" | "preset";
  qa_tone_preset?: string | null;
  qa_writing_sample?: string | null;
  qa_tone_profile?: Record<string, unknown> | null;
  /** Global baseline resume for “vs tailored” comparison when enabled per application. */
  baseline_original_filename?: string | null;
  created_at: string;
  updated_at: string;
}

export interface UserProfileCreate {
  full_name: string;
  location?: string | null;
  email?: string | null;
  phone?: string | null;
  linkedin_url?: string | null;
  target_titles?: string[];
  target_industries?: string[];
  seniority_level?: string;
  employment_type?: string;
  emphasis_skills?: string[];
  exclusions?: string[];
  preferred_tone?: string;
  max_bullets_per_role?: number;
  min_bullets_per_role?: number;
  page_limit?: number;
  bullet_preserve_threshold?: number | null;
  static_prompt?: string | null;
  export_doc_title_template?: string | null;
  qa_tone_source?: "writing_sample" | "preset";
  qa_tone_preset?: string | null;
  qa_writing_sample?: string | null;
  qa_tone_profile?: Record<string, unknown> | null;
}

export type UserProfileUpdate = Partial<Omit<UserProfile, "profile_id" | "created_at" | "updated_at">>;
