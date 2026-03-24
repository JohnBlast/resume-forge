import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import toast from "react-hot-toast";
import { skillsBankApi } from "@/api";
import type { SkillsBankEntryCreate, SkillsBankEntryUpdate } from "@/types";

export function useSkillsBank() {
  return useQuery({
    queryKey: ["skills-bank"],
    queryFn: skillsBankApi.list,
  });
}

export function useSkillSuggestions() {
  return useQuery({
    queryKey: ["skills-bank", "suggestions"],
    queryFn: skillsBankApi.getSuggestions,
  });
}

export function useCreateSkill() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (data: SkillsBankEntryCreate) => skillsBankApi.create(data),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["skills-bank"] });
      toast.success("Skill added");
    },
    onError: (e: Error) => toast.error(e.message),
  });
}

export function useUpdateSkill() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, data }: { id: string; data: SkillsBankEntryUpdate }) =>
      skillsBankApi.update(id, data),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["skills-bank"] });
      toast.success("Skill updated");
    },
    onError: (e: Error) => toast.error(e.message),
  });
}

export function useDeleteSkill() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => skillsBankApi.delete(id),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["skills-bank"] });
      toast.success("Skill deleted");
    },
    onError: (e: Error) => toast.error(e.message),
  });
}
