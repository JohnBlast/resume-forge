import { api } from "./client";

export interface SeedTestDataResponse {
  profile_created: boolean;
  bullets_added: number;
  skills_added: number;
  few_shot_replaced: boolean;
  application_created: boolean;
  application_id: string | null;
  preset_resume_created: boolean;
}

export const seedApi = {
  seedTestData: () =>
    api.post<SeedTestDataResponse>("/seed-test-data").then((r) => r.data),
  seedE2eData: () =>
    api.post<Omit<SeedTestDataResponse, "preset_resume_created">>("/seed-e2e-data").then((r) => r.data),
  resetAndSeed: () =>
    api.post<SeedTestDataResponse>("/reset-and-seed").then((r) => r.data),
};
