import { api } from "./client";
import type {
  SkillsBankEntry,
  SkillsBankEntryCreate,
  SkillsBankEntryUpdate,
} from "@/types";

export type SkillSuggestions = Record<string, string[]>;

export const skillsBankApi = {
  list: () => api.get<SkillsBankEntry[]>("/skills-bank").then((r) => r.data),
  getSuggestions: () =>
    api.get<SkillSuggestions>("/skills-bank/suggestions").then((r) => r.data),
  create: (data: SkillsBankEntryCreate) =>
    api.post<SkillsBankEntry>("/skills-bank", data).then((r) => r.data),
  update: (id: string, data: SkillsBankEntryUpdate) =>
    api.put<SkillsBankEntry>(`/skills-bank/${id}`, data).then((r) => r.data),
  delete: (id: string) => api.delete(`/skills-bank/${id}`),
};
