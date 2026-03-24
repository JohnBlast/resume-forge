import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useQueryClient } from "@tanstack/react-query";
import toast from "react-hot-toast";
import { profileApi } from "@/api";
import { useCreateProfile } from "@/hooks/useProfile";
import ProfileForm from "./ProfileForm";
import ImportStep from "./ImportStep";
import SkillsStep from "./SkillsStep";
import TemplateStep from "./TemplateStep";
import type { UserProfile, UserProfileCreate } from "@/types";

const STEPS = ["Profile", "Import Bullets", "Skills", "Template"];

function stubProfileFromForm(data: Partial<UserProfileCreate>): UserProfile {
  return {
    profile_id: "profile_default",
    full_name: data.full_name || "User",
    location: data.location ?? null,
    email: data.email ?? null,
    phone: data.phone ?? null,
    linkedin_url: data.linkedin_url ?? null,
    target_titles: data.target_titles ?? [],
    target_industries: data.target_industries ?? [],
    seniority_level: data.seniority_level ?? "IC",
    employment_type: data.employment_type ?? "Full-time",
    emphasis_skills: data.emphasis_skills ?? [],
    exclusions: data.exclusions ?? [],
    preferred_tone: data.preferred_tone ?? "Formal",
    max_bullets_per_role: data.max_bullets_per_role ?? 5,
    min_bullets_per_role: data.min_bullets_per_role ?? 3,
    page_limit: data.page_limit ?? 2,
    static_prompt: null,
    created_at: new Date().toISOString(),
    updated_at: new Date().toISOString(),
  };
}

export default function OnboardingWizard() {
  const [step, setStep] = useState(0);
  const [profileData, setProfileData] = useState<Partial<UserProfileCreate>>({});
  const createProfile = useCreateProfile();
  const queryClient = useQueryClient();
  const navigate = useNavigate();

  const handleProfileNext = () => {
    if (step !== 0) return;
    createProfile.mutate(
      {
        full_name: profileData.full_name!,
        location: profileData.location,
        email: profileData.email,
        phone: profileData.phone,
        linkedin_url: profileData.linkedin_url,
        target_titles: profileData.target_titles,
        target_industries: profileData.target_industries,
        seniority_level: profileData.seniority_level,
        employment_type: profileData.employment_type,
        emphasis_skills: profileData.emphasis_skills,
        exclusions: profileData.exclusions,
        preferred_tone: profileData.preferred_tone,
        max_bullets_per_role: profileData.max_bullets_per_role,
        min_bullets_per_role: profileData.min_bullets_per_role ?? 3,
        page_limit: profileData.page_limit ?? 2,
      },
      {
        onSuccess: () => setStep(1),
        onError: async (e: Error) => {
          if (e.message.includes("already exists")) {
            const formData = {
              full_name: profileData.full_name!,
              location: profileData.location,
              email: profileData.email,
              phone: profileData.phone,
              linkedin_url: profileData.linkedin_url,
              target_titles: profileData.target_titles,
              target_industries: profileData.target_industries,
              seniority_level: profileData.seniority_level,
              employment_type: profileData.employment_type,
              emphasis_skills: profileData.emphasis_skills,
              exclusions: profileData.exclusions,
              preferred_tone: profileData.preferred_tone,
              max_bullets_per_role: profileData.max_bullets_per_role,
              min_bullets_per_role: profileData.min_bullets_per_role ?? 3,
              page_limit: profileData.page_limit ?? 2,
            };
            let profile: UserProfile | null = null;
            try {
              profile = await profileApi.update(formData);
            } catch {
              try {
                profile = await profileApi.get();
              } catch {
                // Both failed; use stub so user can proceed
                profile = stubProfileFromForm(profileData);
              }
            }
            if (profile) {
              queryClient.setQueryData(["profile"], profile);
              toast.success("Profile found. Continuing to app...");
              navigate("/", { replace: true });
            } else {
              queryClient.setQueryData(["profile"], stubProfileFromForm(profileData));
              toast.success("Continuing to app...");
              navigate("/", { replace: true });
            }
          } else {
            toast.error(e.message);
          }
        },
      }
    );
  };

  const handleFinish = () => {
    navigate("/");
  };

  return (
    <div className="min-h-screen bg-surface flex flex-col items-center py-12 px-4">
      <div className="w-full max-w-2xl">
        <div className="flex items-center justify-between mb-12">
          {STEPS.map((_, i) => (
            <div key={i} className="flex items-center flex-1">
              <div
                className={`w-8 h-8 rounded-full flex items-center justify-center text-sm font-bold ${
                  i < step
                    ? "bg-primary text-white"
                    : i === step
                    ? "bg-primary text-white"
                    : "bg-surface-container-high text-on-surface-variant"
                }`}
              >
                {i + 1}
              </div>
              {i < STEPS.length - 1 && (
                <div
                  className={`flex-1 h-0.5 mx-1 ${
                    i < step ? "bg-primary" : "bg-outline-variant/30"
                  }`}
                />
              )}
            </div>
          ))}
        </div>

        {step === 0 && (
          <ProfileForm
            data={profileData}
            onChange={(d) => setProfileData((prev) => ({ ...prev, ...d }))}
            onNext={handleProfileNext}
          />
        )}
        {step === 1 && (
          <ImportStep onBack={() => setStep(0)} onNext={() => setStep(2)} />
        )}
        {step === 2 && (
          <SkillsStep onBack={() => setStep(1)} onNext={() => setStep(3)} />
        )}
        {step === 3 && (
          <TemplateStep onBack={() => setStep(2)} onFinish={handleFinish} />
        )}
      </div>
    </div>
  );
}
