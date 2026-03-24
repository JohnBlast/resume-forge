import { api } from "./client";
import type { UserProfile, UserProfileCreate, UserProfileUpdate } from "@/types";

export const profileApi = {
  get: () => api.get<UserProfile | null>("/profile").then((r) => r.data),
  create: (data: UserProfileCreate) =>
    api.post<UserProfile>("/profile", data).then((r) => r.data),
  update: (data: UserProfileUpdate) =>
    api.put<UserProfile>("/profile", data).then((r) => r.data),
  uploadBaseline: (file: File) => {
    const form = new FormData();
    form.append("file", file);
    return api
      .post<{ original_filename: string | null; extracted_text_preview: string }>(
        "/profile/baseline",
        form,
        {
          headers: { "Content-Type": "multipart/form-data" },
          timeout: 60_000,
        }
      )
      .then((r) => r.data);
  },
  deleteBaseline: () => api.delete("/profile/baseline"),
  regenerateStaticPrompt: () =>
    api
      .post<{ static_prompt: string; profile: UserProfile | null }>(
        "/profile/regenerate-static-prompt"
      )
      .then((r) => r.data),
};
