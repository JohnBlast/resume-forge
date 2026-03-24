import { useState, useEffect } from "react";
import {
  useProfile,
  useRegenerateStaticPrompt,
  useUpdateProfile,
} from "@/hooks/useProfile";

export default function StaticPromptEditor() {
  const { data: profile } = useProfile();
  const updateProfile = useUpdateProfile();
  const regenerateStaticPrompt = useRegenerateStaticPrompt();
  const [prompt, setPrompt] = useState(profile?.static_prompt ?? "");

  useEffect(() => {
    if (profile) setPrompt(profile.static_prompt ?? "");
  }, [profile]);

  const handleSave = async () => {
    await updateProfile.mutateAsync({ static_prompt: prompt || null });
  };

  const handleReset = async () => {
    const result = await regenerateStaticPrompt.mutateAsync();
    setPrompt(result.static_prompt);
  };

  return (
    <div className="space-y-4 max-w-2xl">
      <h2 className="font-headline text-xl font-bold">Static Prompt</h2>
      <p className="text-sm text-on-surface-variant">
        Custom instructions prepended to recommendation prompts.
      </p>
      <textarea
        value={prompt}
        onChange={(e) => setPrompt(e.target.value)}
        rows={12}
        className="w-full font-mono bg-surface-container-low border-none rounded-xl px-4 py-3 text-sm"
        placeholder="Optional custom instructions..."
      />
      <div className="flex gap-2">
        <button
          onClick={handleSave}
          disabled={updateProfile.isPending}
          className="px-6 py-2.5 bg-gradient-to-br from-primary to-primary-container text-white rounded-xl font-semibold shadow-cta disabled:opacity-50"
        >
          Save
        </button>
        <button
          onClick={handleReset}
          disabled={regenerateStaticPrompt.isPending}
          className="px-6 py-2.5 bg-surface-container-low rounded-xl font-medium hover:bg-surface-container disabled:opacity-50"
        >
          Reset to Default
        </button>
      </div>
    </div>
  );
}
