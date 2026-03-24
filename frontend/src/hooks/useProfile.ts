import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import toast from "react-hot-toast";
import { profileApi } from "@/api";
import type { UserProfileCreate, UserProfileUpdate } from "@/types";

const PROFILE_FETCH_TIMEOUT_MS = 8000;

export function useProfile() {
  return useQuery({
    queryKey: ["profile"],
    queryFn: async () => {
      const timeout = new Promise<null>((resolve) =>
        setTimeout(() => resolve(null), PROFILE_FETCH_TIMEOUT_MS)
      );
      const result = await Promise.race([profileApi.get(), timeout]);
      return result ?? null;
    },
    retry: false,
  });
}

export function useCreateProfile() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (data: UserProfileCreate) => profileApi.create(data),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["profile"] });
      toast.success("Profile created");
    },
    onError: (e: Error) => {
      if (!e.message.includes("already exists")) toast.error(e.message);
    },
  });
}

export function useUpdateProfile() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (data: UserProfileUpdate) => profileApi.update(data),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["profile"] });
      toast.success("Profile updated");
    },
    onError: (e: Error) => toast.error(e.message),
  });
}

export function useRegenerateStaticPrompt() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () => profileApi.regenerateStaticPrompt(),
    retry: false,
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["profile"] });
      toast.success("Static prompt regenerated");
    },
    onError: (e: Error) => toast.error(e.message),
  });
}

export function useUploadProfileBaseline() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (file: File) => profileApi.uploadBaseline(file),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["profile"] });
      qc.invalidateQueries({ queryKey: ["applications"] });
      toast.success("Baseline resume uploaded");
    },
    onError: (e: Error) => toast.error(e.message || "Failed to upload baseline"),
  });
}

export function useDeleteProfileBaseline() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () => profileApi.deleteBaseline(),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["profile"] });
      qc.invalidateQueries({ queryKey: ["applications"] });
      toast.success("Baseline resume removed");
    },
    onError: (e: Error) => toast.error(e.message || "Failed to remove baseline"),
  });
}
