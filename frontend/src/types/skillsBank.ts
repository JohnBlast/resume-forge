export interface SkillsBankEntry {
  skill_id: string;
  skill_name: string;
  category: string;
  created_at: string;
  updated_at: string;
}

export interface SkillsBankEntryCreate {
  skill_id?: string;
  skill_name: string;
  category: string;
}

export type SkillsBankEntryUpdate = Partial<
  Omit<SkillsBankEntry, "skill_id" | "created_at" | "updated_at">
>;
