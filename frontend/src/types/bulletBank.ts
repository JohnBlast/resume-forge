export interface BulletBankEntry {
  bullet_id: string;
  company: string;
  job_title: string;
  date_range_start: string | null;
  date_range_end: string | null;
  start_month?: number | null;
  start_year?: number | null;
  end_month?: number | null;
  end_year?: number | null;
  bullet_text: string;
  early_career: boolean;
  city: string | null;
  country: string | null;
  product: string | null;
  import_source: string;
  created_at: string;
  updated_at: string;
}

export interface BulletBankEntryCreate {
  bullet_id?: string;
  company: string;
  job_title: string;
  date_range_start?: string | null;
  date_range_end?: string | null;
  start_month?: number | null;
  start_year?: number | null;
  end_month?: number | null;
  end_year?: number | null;
  bullet_text: string;
  early_career?: boolean;
  city?: string | null;
  country?: string | null;
  product?: string | null;
  import_source?: string;
}

export type BulletBankEntryUpdate = Partial<
  Omit<BulletBankEntry, "bullet_id" | "import_source" | "created_at" | "updated_at">
>;

export interface BulletBankImportResult {
  imported_count: number;
  rejected_count: number;
  errors: Array<{ row: number; errors?: string[]; message?: string }>;
}

export interface BulkUpdateRolePayload {
  bullet_ids: string[];
  company?: string;
  job_title?: string;
  date_range_start?: string | null;
  date_range_end?: string | null;
  start_month?: number | null;
  start_year?: number | null;
  end_month?: number | null;
  end_year?: number | null;
  city?: string | null;
  country?: string | null;
  product?: string | null;
  early_career?: boolean;
}
