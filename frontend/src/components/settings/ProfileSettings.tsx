import { useState, useEffect } from "react";
import { Link } from "react-router-dom";
import {
  useProfile,
  useUpdateProfile,
  useCreateProfile,
} from "@/hooks/useProfile";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "react-router-dom";
import toast from "react-hot-toast";
import { seedApi } from "@/api";
import type { UserProfileCreate, UserProfileUpdate } from "@/types";
import { Select } from "@/components/common/Select";
import { PageLoadingSkeleton } from "@/components/common/Skeleton";
import BaselineUpload from "@/components/application/BaselineUpload";

const TONES = ["Formal", "Confident & direct", "Conversational"];
const SENIORITY = ["IC", "Leadership", "Either"];
const EMPLOYMENT = ["Full-time", "Contract", "Either"];

function isValidEmail(s: string): boolean {
  return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(s.trim());
}
function isValidLinkedInUrl(s: string): boolean {
  const trimmed = s.trim();
  if (!trimmed) return true;
  try {
    const u = new URL(
      trimmed.startsWith("http") ? trimmed : `https://${trimmed}`
    );
    return u.hostname.includes("linkedin.com");
  } catch {
    return false;
  }
}

type ProfileValidation = Partial<Record<keyof UserProfileCreate, string>>;
function validateProfile(data: Partial<UserProfileCreate>): ProfileValidation {
  const err: ProfileValidation = {};
  if (!data.full_name?.trim()) err.full_name = "Full name is required";
  if (data.email?.trim() && !isValidEmail(data.email)) {
    err.email = "Enter a valid email address";
  }
  if (data.linkedin_url?.trim() && !isValidLinkedInUrl(data.linkedin_url)) {
    err.linkedin_url =
      "Enter a valid LinkedIn URL (e.g. linkedin.com/in/username)";
  }
  const bullets = data.max_bullets_per_role ?? 5;
  if (bullets < 1 || bullets > 10)
    err.max_bullets_per_role = "Must be between 1 and 10";
  const minB = data.min_bullets_per_role ?? 3;
  if (minB < 1 || minB > 10) err.min_bullets_per_role = "Must be between 1 and 10";
  if (minB > bullets) {
    err.min_bullets_per_role = "Cannot exceed max bullets per role";
  }
  const pages = data.page_limit ?? 2;
  if (pages < 1 || pages > 10)
    err.page_limit = "Must be between 1 and 10";
  const pt = data.bullet_preserve_threshold;
  if (pt != null && (pt < 1 || pt > 100)) {
    err.bullet_preserve_threshold = "Must be between 1 and 100, or leave empty to always rewrite";
  }
  return err;
}

function ProfileSwitcher() {
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const resetAndSeed = useMutation({
    mutationFn: () => seedApi.resetAndSeed(),
    onSuccess: (data) => {
      queryClient.invalidateQueries({ queryKey: ["profile"] });
      queryClient.invalidateQueries({ queryKey: ["applications"] });
      queryClient.invalidateQueries({ queryKey: ["bulletBank"] });
      queryClient.invalidateQueries({ queryKey: ["skillsBank"] });
      toast.success("Demo profile loaded.");
      if (data.application_id) {
        navigate(`/applications/${data.application_id}`);
      } else {
        navigate("/");
      }
    },
    onError: (e: Error) => toast.error(e.message),
  });
  return (
    <button
      type="button"
      onClick={() => resetAndSeed.mutate()}
      disabled={resetAndSeed.isPending}
      className="px-4 py-2 rounded-lg bg-amber-500/10 text-amber-700 border border-amber-300/50 text-sm font-medium hover:bg-amber-500/20 disabled:opacity-50"
    >
      {resetAndSeed.isPending ? "Loading…" : "Reset & load demo profile"}
    </button>
  );
}

function TagInput({
  value,
  onChange,
  placeholder,
}: {
  value: string[];
  onChange: (v: string[]) => void;
  placeholder?: string;
}) {
  const [input, setInput] = useState("");

  const add = () => {
    const t = input.trim();
    if (t && !value.includes(t)) {
      onChange([...value, t]);
      setInput("");
    }
  };

  const remove = (i: number) => onChange(value.filter((_, j) => j !== i));

  return (
    <div className="flex flex-wrap gap-2 p-3 bg-surface-container-low rounded-xl border border-outline-variant/20">
      {value.map((tag, i) => (
        <span
          key={i}
          className="inline-flex items-center gap-1 px-2 py-1 bg-primary text-white text-xs font-bold rounded-lg"
        >
          {tag}
          <button
            type="button"
            onClick={() => remove(i)}
            className="hover:bg-white/20 rounded p-0.5"
          >
            ×
          </button>
        </span>
      ))}
      <input
        type="text"
        value={input}
        onChange={(e) => setInput(e.target.value)}
        onKeyDown={(e) => e.key === "Enter" && (e.preventDefault(), add())}
        placeholder={placeholder}
        className="flex-1 min-w-[120px] bg-transparent border-none outline-none text-sm"
      />
    </div>
  );
}

export default function ProfileSettings() {
  const { data: profile, isLoading } = useProfile();
  const queryClient = useQueryClient();
  const updateProfile = useUpdateProfile();
  const createProfile = useCreateProfile();
  const [form, setForm] = useState<Partial<UserProfileCreate>>({});
  const [errors, setErrors] = useState<ProfileValidation>({});
  const [touched, setTouched] = useState<Set<string>>(new Set());

  useEffect(() => {
    if (profile) {
      setForm({
        full_name: profile.full_name,
        location: profile.location,
        email: profile.email,
        phone: profile.phone,
        linkedin_url: profile.linkedin_url,
        target_titles: profile.target_titles,
        target_industries: profile.target_industries,
        seniority_level: profile.seniority_level,
        employment_type: profile.employment_type,
        emphasis_skills: profile.emphasis_skills,
        exclusions: profile.exclusions,
        preferred_tone: profile.preferred_tone,
        max_bullets_per_role: profile.max_bullets_per_role,
        min_bullets_per_role: profile.min_bullets_per_role ?? 3,
        page_limit: profile.page_limit ?? 2,
        bullet_preserve_threshold: profile.bullet_preserve_threshold ?? null,
      });
    } else {
      setForm({
        seniority_level: "IC",
        employment_type: "Full-time",
        preferred_tone: "Formal",
        max_bullets_per_role: 5,
        min_bullets_per_role: 3,
        page_limit: 2,
        bullet_preserve_threshold: null,
      });
    }
  }, [profile]);

  const handleChange = (updates: Partial<UserProfileCreate>) =>
    setForm((prev) => ({ ...prev, ...updates }));

  const markTouched = (field: string) =>
    setTouched((prev) => new Set([...prev, field]));

  const getError = (field: keyof UserProfileCreate) =>
    touched.has(field) ? errors[field] : undefined;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    const nextErrors = validateProfile(form);
    setErrors(nextErrors);
    setTouched(new Set(Object.keys(nextErrors)));
    if (Object.keys(nextErrors).length > 0) return;

    try {
      if (profile) {
        await updateProfile.mutateAsync(form as UserProfileUpdate);
      } else {
        await createProfile.mutateAsync({
          full_name: form.full_name!,
          location: form.location,
          email: form.email,
          phone: form.phone,
          linkedin_url: form.linkedin_url,
          target_titles: form.target_titles,
          target_industries: form.target_industries,
          seniority_level: form.seniority_level,
          employment_type: form.employment_type,
          emphasis_skills: form.emphasis_skills,
          exclusions: form.exclusions,
          preferred_tone: form.preferred_tone,
          max_bullets_per_role: form.max_bullets_per_role,
          min_bullets_per_role: form.min_bullets_per_role ?? 3,
          page_limit: form.page_limit ?? 2,
          bullet_preserve_threshold: form.bullet_preserve_threshold ?? null,
        });
      }
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Failed to save profile";
      if (msg.toLowerCase().includes("already exists")) {
        await queryClient.invalidateQueries({ queryKey: ["profile"] });
        toast.success("Profile found. Use Save Changes to update.");
      }
      // useCreateProfile/useUpdateProfile onError shows toast for other errors
    }
  };

  if (isLoading) {
    return <PageLoadingSkeleton />;
  }

  const isCreate = !profile;
  const invalidCount = Object.keys(errors).length;
  const hasErrors = invalidCount > 0;

  return (
    <div className="space-y-10 max-w-2xl">
      <form onSubmit={handleSubmit} className="space-y-6">
        <h2 className="font-headline text-xl font-bold">Profile</h2>

        <div className="p-4 bg-surface-container-low rounded-xl border border-outline-variant/20">
          <p className="text-[10px] font-bold text-outline uppercase tracking-wider mb-1">
            Required
          </p>
          <p className="text-sm text-on-surface-variant">
            Full name is required. All other fields are optional but improve
            JD fit recommendations.
          </p>
          {hasErrors && (
            <p className="mt-2 text-sm text-rose-600 font-medium">
              Please fix {invalidCount}{" "}
              {invalidCount === 1 ? "error" : "errors"} below.
            </p>
          )}
        </div>

        <div className="space-y-4">
          <div>
            <label className="block text-[10px] font-bold text-outline uppercase tracking-wider mb-1">
              Full Name <span className="text-rose-500">*</span>
            </label>
            <input
              type="text"
              value={form.full_name ?? ""}
              onChange={(e) => handleChange({ full_name: e.target.value })}
              onBlur={() => markTouched("full_name")}
              className={`w-full bg-surface-container-low border-none rounded-xl px-4 py-3 text-sm focus:ring-2 focus:ring-primary/40 ${
                getError("full_name") ? "ring-2 ring-rose-500" : ""
              }`}
              placeholder="Jane Doe"
            />
            {getError("full_name") && (
              <p className="mt-1 text-xs text-rose-600 flex items-center gap-1">
                <span>!</span> {errors.full_name}
              </p>
            )}
          </div>
          <div>
            <label className="block text-[10px] font-bold text-outline uppercase tracking-wider mb-1">
              Location <span className="text-outline/70 text-[9px]">(optional)</span>
            </label>
            <input
              type="text"
              value={form.location ?? ""}
              onChange={(e) => handleChange({ location: e.target.value || null })}
              className="w-full bg-surface-container-low border-none rounded-xl px-4 py-3 text-sm"
              placeholder="San Francisco, CA"
            />
          </div>
          <div>
            <label className="block text-[10px] font-bold text-outline uppercase tracking-wider mb-1">
              Email <span className="text-outline/70 text-[9px]">(optional)</span>
            </label>
            <input
              type="email"
              value={form.email ?? ""}
              onChange={(e) => handleChange({ email: e.target.value || null })}
              onBlur={() => markTouched("email")}
              className={`w-full bg-surface-container-low border-none rounded-xl px-4 py-3 text-sm ${
                getError("email") ? "ring-2 ring-rose-500" : ""
              }`}
              placeholder="jane@example.com"
            />
            {getError("email") && (
              <p className="mt-1 text-xs text-rose-600 flex items-center gap-1">
                <span>!</span> {errors.email}
              </p>
            )}
          </div>
          <div>
            <label className="block text-[10px] font-bold text-outline uppercase tracking-wider mb-1">
              Phone <span className="text-outline/70 text-[9px]">(optional)</span>
            </label>
            <input
              type="tel"
              value={form.phone ?? ""}
              onChange={(e) => handleChange({ phone: e.target.value || null })}
              className="w-full bg-surface-container-low border-none rounded-xl px-4 py-3 text-sm"
              placeholder="+1 555-123-4567"
            />
          </div>
          <div>
            <label className="block text-[10px] font-bold text-outline uppercase tracking-wider mb-1">
              LinkedIn URL <span className="text-outline/70 text-[9px]">(optional)</span>
            </label>
            <input
              type="url"
              value={form.linkedin_url ?? ""}
              onChange={(e) =>
                handleChange({ linkedin_url: e.target.value || null })
              }
              onBlur={() => markTouched("linkedin_url")}
              className={`w-full bg-surface-container-low border-none rounded-xl px-4 py-3 text-sm ${
                getError("linkedin_url") ? "ring-2 ring-rose-500" : ""
              }`}
              placeholder="linkedin.com/in/username"
            />
            {getError("linkedin_url") && (
              <p className="mt-1 text-xs text-rose-600 flex items-center gap-1">
                <span>!</span> {errors.linkedin_url}
              </p>
            )}
          </div>
          <div>
            <label className="block text-[10px] font-bold text-outline uppercase tracking-wider mb-1">
              Target Job Titles <span className="text-outline/70 text-[9px]">(optional)</span>
            </label>
            <TagInput
              value={form.target_titles ?? []}
              onChange={(v) => handleChange({ target_titles: v })}
              placeholder="Add title..."
            />
          </div>
          <div>
            <label className="block text-[10px] font-bold text-outline uppercase tracking-wider mb-1">
              Target Industries <span className="text-outline/70 text-[9px]">(optional)</span>
            </label>
            <TagInput
              value={form.target_industries ?? []}
              onChange={(v) => handleChange({ target_industries: v })}
              placeholder="Add industry..."
            />
          </div>
          <div>
            <label className="block text-[10px] font-bold text-outline uppercase tracking-wider mb-1">
              Seniority
            </label>
            <div className="flex gap-4">
              {SENIORITY.map((s) => (
                <label key={s} className="flex items-center gap-2">
                  <input
                    type="radio"
                    name="seniority"
                    checked={(form.seniority_level ?? "IC") === s}
                    onChange={() => handleChange({ seniority_level: s })}
                  />
                  <span className="text-sm">{s}</span>
                </label>
              ))}
            </div>
          </div>
          <div>
            <label className="block text-[10px] font-bold text-outline uppercase tracking-wider mb-1">
              Employment Type
            </label>
            <div className="flex gap-4">
              {EMPLOYMENT.map((e) => (
                <label key={e} className="flex items-center gap-2">
                  <input
                    type="radio"
                    name="employment"
                    checked={(form.employment_type ?? "Full-time") === e}
                    onChange={() => handleChange({ employment_type: e })}
                  />
                  <span className="text-sm">{e}</span>
                </label>
              ))}
            </div>
          </div>
          <div>
            <label className="block text-[10px] font-bold text-outline uppercase tracking-wider mb-1">
              Preferred Tone
            </label>
            <Select
              value={form.preferred_tone ?? "Formal"}
              onChange={(v) => handleChange({ preferred_tone: v })}
              options={TONES.map((t) => ({ value: t, label: t }))}
            />
          </div>
          <div>
            <label className="block text-[10px] font-bold text-outline uppercase tracking-wider mb-1">
              Min bullets per role <span className="text-outline/70 text-[9px]">(1–10)</span>
            </label>
            <input
              type="number"
              min={1}
              max={10}
              value={form.min_bullets_per_role ?? 3}
              onChange={(e) =>
                handleChange({ min_bullets_per_role: parseInt(e.target.value, 10) || 3 })
              }
              onBlur={() => markTouched("min_bullets_per_role")}
              className={`w-full max-w-xs bg-surface-container-low border-none rounded-xl px-4 py-3 text-sm ${
                getError("min_bullets_per_role") ? "ring-2 ring-rose-500" : ""
              }`}
            />
            <p className="mt-1 text-xs text-on-surface-variant">
              Generation aims for at least this many bullets per expanded role when the bank has enough relevant lines.
            </p>
            {getError("min_bullets_per_role") && (
              <p className="mt-1 text-xs text-rose-600">{errors.min_bullets_per_role}</p>
            )}
          </div>
          <div>
            <label className="block text-[10px] font-bold text-outline uppercase tracking-wider mb-1">
              Max Bullets Per Role <span className="text-outline/70 text-[9px]">(1–10)</span>
            </label>
            <input
              type="number"
              min={1}
              max={10}
              value={form.max_bullets_per_role ?? 5}
              onChange={(e) =>
                handleChange({ max_bullets_per_role: parseInt(e.target.value) || 5 })
              }
              onBlur={() => markTouched("max_bullets_per_role")}
              className={`w-full max-w-xs bg-surface-container-low border-none rounded-xl px-4 py-3 text-sm ${
                getError("max_bullets_per_role") ? "ring-2 ring-rose-500" : ""
              }`}
            />
            {getError("max_bullets_per_role") && (
              <p className="mt-1 text-xs text-rose-600">{errors.max_bullets_per_role}</p>
            )}
          </div>
          <div>
            <label className="block text-[10px] font-bold text-outline uppercase tracking-wider mb-1">
              Resume page limit <span className="text-outline/70 text-[9px]">(1–10)</span>
            </label>
            <input
              type="number"
              min={1}
              max={10}
              value={form.page_limit ?? 2}
              onChange={(e) =>
                handleChange({ page_limit: parseInt(e.target.value, 10) || 2 })
              }
              onBlur={() => markTouched("page_limit")}
              className={`w-full max-w-xs bg-surface-container-low border-none rounded-xl px-4 py-3 text-sm ${
                getError("page_limit") ? "ring-2 ring-rose-500" : ""
              }`}
            />
            <p className="mt-1 text-xs text-on-surface-variant">
              Generation uses this as a rough page budget when selecting and rewriting bullets.
            </p>
            {getError("page_limit") && (
              <p className="mt-1 text-xs text-rose-600">{errors.page_limit}</p>
            )}
          </div>
          <div>
            <label className="block text-[10px] font-bold text-outline uppercase tracking-wider mb-1">
              Preserve bullets above relevance score{" "}
              <span className="text-outline/70 text-[9px] font-normal">(optional)</span>
            </label>
            <input
              type="number"
              min={1}
              max={100}
              value={form.bullet_preserve_threshold ?? ""}
              onChange={(e) => {
                const v = e.target.value;
                if (v === "") handleChange({ bullet_preserve_threshold: null });
                else {
                  const n = parseInt(v, 10);
                  if (!Number.isNaN(n)) handleChange({ bullet_preserve_threshold: n });
                }
              }}
              onBlur={() => markTouched("bullet_preserve_threshold")}
              className={`w-full max-w-xs bg-surface-container-low border-none rounded-xl px-4 py-3 text-sm ${
                getError("bullet_preserve_threshold") ? "ring-2 ring-rose-500" : ""
              }`}
              placeholder="e.g. 85 (empty = always rewrite)"
            />
            <p className="mt-1 text-xs text-on-surface-variant">
              During generation, bullets the model scores at or above this (0–100) JD relevance keep your bank text
              verbatim instead of being rewritten.
            </p>
            {getError("bullet_preserve_threshold") && (
              <p className="mt-1 text-xs text-rose-600">{errors.bullet_preserve_threshold}</p>
            )}
          </div>
          <div>
            <label className="block text-[10px] font-bold text-outline uppercase tracking-wider mb-1">
              Skills to Emphasise
            </label>
            <TagInput
              value={form.emphasis_skills ?? []}
              onChange={(v) => handleChange({ emphasis_skills: v })}
              placeholder="Add skill..."
            />
          </div>
          <div>
            <label className="block text-[10px] font-bold text-outline uppercase tracking-wider mb-1">
              Exclusions
            </label>
            <TagInput
              value={form.exclusions ?? []}
              onChange={(v) => handleChange({ exclusions: v })}
              placeholder="Add exclusion..."
            />
          </div>
        </div>

        <button
          type="submit"
          disabled={
            (isCreate ? createProfile : updateProfile).isPending
          }
          className="px-6 py-2.5 bg-gradient-to-br from-primary to-primary-container text-white rounded-xl font-semibold shadow-cta disabled:opacity-50"
        >
          {isCreate
            ? createProfile.isPending
              ? "Creating..."
              : "Create Profile"
            : updateProfile.isPending
              ? "Saving..."
              : "Save Changes"}
        </button>
      </form>

      {profile && (
        <section className="mt-10 p-4 rounded-xl border border-outline-variant/30 bg-surface-container-low/50">
          <h3 className="text-sm font-bold text-on-surface mb-1">Baseline resume (comparison)</h3>
          <p className="text-xs text-on-surface-variant mb-3">
            Upload your current resume once. On each application, turn on &quot;Compare with existing resume&quot; to
            measure HR and ATS improvements vs your tailored version.
          </p>
          <BaselineUpload />
        </section>
      )}

      <div className="mt-10 p-4 rounded-xl border border-outline-variant/30 bg-surface-container-low/50">
        <h3 className="text-sm font-bold text-on-surface mb-1">Profile switcher</h3>
        <p className="text-xs text-on-surface-variant mb-3">
          Stuck? Reset all data and load a demo profile (Jordan Ellison) with bullets, skills, and a sample application.
        </p>
        <ProfileSwitcher />
      </div>

      {profile && (
        <section className="pt-8 border-t border-outline-variant/30">
          <p className="text-sm text-on-surface-variant">
            Manage bullets in{" "}
            <Link to="/bullet-bank" className="text-primary font-medium hover:underline">
              Bullet Bank
            </Link>
            {" "}(import from CSV, parse resume). Manage skills in{" "}
            <Link to="/skills-bank" className="text-primary font-medium hover:underline">
              Skills Bank
            </Link>.
          </p>
        </section>
      )}
    </div>
  );
}
