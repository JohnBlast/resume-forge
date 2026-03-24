export type QAQuestionType =
  | "behavioral"
  | "fit_motivation"
  | "skill_validation"
  | "gap_probing"
  | "logistics"
  | "sensitive";

export type QAAnswerStrategy =
  | "strong_match"
  | "partial_match"
  | "gap_reframe"
  | "decline";

export type EvidenceRelevance = "direct" | "adjacent" | "transferable";

export type EvidenceBullet = {
  bullet_id: string;
  bullet_text: string;
  relevance: EvidenceRelevance;
};

export type ToneProfile = {
  source: "writing_sample" | "preset";
  avg_sentence_length: number;
  vocabulary_level: "simple" | "moderate" | "sophisticated";
  formality: number;
  punctuation_style: string;
  sample_markers: string[];
};

export type QAQuestionResult = {
  result_id: string;
  question_text: string;
  question_type: string;
  answer_text: string;
  answer_strategy: string;
  confidence: number;
  evidence_bullets: EvidenceBullet[];
  gap_acknowledged: boolean;
  warnings: string[];
  was_edited?: boolean;
  was_copied?: boolean;
};

export type QAGenerateRequest = {
  questions: string[];
  max_words?: number;
};

export type QAGenerateResponse = {
  session_id: string;
  tone_profile: ToneProfile;
  questions: QAQuestionResult[];
  generation_metadata: Record<string, unknown>;
};

export type QAGetResponse = {
  session_id: string;
  tone_profile?: ToneProfile | null;
  tone_source: string;
  tone_preset?: string | null;
  questions: QAQuestionResult[];
};

export type QAResultPatchRequest = {
  answer_text?: string;
  was_edited?: boolean;
  was_copied?: boolean;
};
