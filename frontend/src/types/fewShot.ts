export interface FewShotExample {
  example_id: string;
  profile_id: string;
  weak_bullet: string;
  strong_bullet: string;
  created_at: string;
  updated_at: string;
}

export interface FewShotExampleCreate {
  example_id?: string;
  weak_bullet: string;
  strong_bullet: string;
}

export type FewShotExampleUpdate = Partial<Pick<FewShotExample, "weak_bullet" | "strong_bullet">>;
