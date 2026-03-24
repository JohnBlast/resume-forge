import { useState } from "react";
import type { UserProfileCreate } from "@/types";
import { Select } from "@/components/common/Select";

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
    const u = new URL(trimmed.startsWith("http") ? trimmed : `https://${trimmed}`);
    return u.hostname.includes("linkedin.com");
  } catch {
    return false;
  }
}

interface Props {
  data: Partial<UserProfileCreate>;
  onChange: (data: Partial<UserProfileCreate>) => void;
  onNext: () => void;
}

export type ProfileValidation = Partial<Record<keyof UserProfileCreate, string>>;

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

function validateProfile(data: Partial<UserProfileCreate>): ProfileValidation {
  const err: ProfileValidation = {};
  if (!data.full_name?.trim()) err.full_name = "Full name is required";
  if (data.email?.trim() && !isValidEmail(data.email)) {
    err.email = "Enter a valid email address";
  }
  if (data.linkedin_url?.trim() && !isValidLinkedInUrl(data.linkedin_url)) {
    err.linkedin_url = "Enter a valid LinkedIn URL (e.g. linkedin.com/in/username)";
  }
  const bullets = data.max_bullets_per_role ?? 5;
  if (bullets < 1 || bullets > 10) err.max_bullets_per_role = "Must be between 1 and 10";
  return err;
}

export default function ProfileForm({ data, onChange, onNext }: Props) {
  const [errors, setErrors] = useState<ProfileValidation>({});
  const [touched, setTouched] = useState<Set<string>>(new Set());

  const handleNext = () => {
    const nextErrors = validateProfile(data);
    setErrors(nextErrors);
    if (Object.keys(nextErrors).length > 0) {
      setTouched(new Set(Object.keys(nextErrors)));
      return;
    }
    onNext();
  };

  const markTouched = (field: string) =>
    setTouched((prev) => new Set([...prev, field]));

  const getError = (field: keyof UserProfileCreate) =>
    touched.has(field) ? errors[field] : undefined;

  const invalidCount = Object.keys(errors).length;
  const hasErrors = invalidCount > 0;

  return (
    <div className="max-w-2xl space-y-6">
      <h2 className="font-headline text-2xl font-bold text-on-surface">Profile</h2>

      <div className="p-4 bg-surface-container-low rounded-xl border border-outline-variant/20">
        <p className="text-[10px] font-bold text-outline uppercase tracking-wider mb-1">
          Required
        </p>
        <p className="text-sm text-on-surface-variant">
          Full name is required. All other fields are optional but improve JD fit recommendations.
        </p>
        {hasErrors && (
          <p className="mt-2 text-sm text-rose-600 font-medium">
            Please fix {invalidCount} {invalidCount === 1 ? "error" : "errors"} below.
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
            value={data.full_name ?? ""}
            onChange={(e) => onChange({ full_name: e.target.value })}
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
            value={data.location ?? ""}
            onChange={(e) => onChange({ location: e.target.value || null })}
            className="w-full bg-surface-container-low border-none rounded-xl px-4 py-3 text-sm focus:ring-2 focus:ring-primary/40"
            placeholder="San Francisco, CA"
          />
        </div>
        <div>
          <label className="block text-[10px] font-bold text-outline uppercase tracking-wider mb-1">
            Email <span className="text-outline/70 text-[9px]">(optional)</span>
          </label>
          <input
            type="email"
            value={data.email ?? ""}
            onChange={(e) => onChange({ email: e.target.value || null })}
            onBlur={() => markTouched("email")}
            className={`w-full bg-surface-container-low border-none rounded-xl px-4 py-3 text-sm focus:ring-2 focus:ring-primary/40 ${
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
            LinkedIn URL <span className="text-outline/70 text-[9px]">(optional)</span>
          </label>
          <input
            type="url"
            value={data.linkedin_url ?? ""}
            onChange={(e) => onChange({ linkedin_url: e.target.value || null })}
            onBlur={() => markTouched("linkedin_url")}
            className={`w-full bg-surface-container-low border-none rounded-xl px-4 py-3 text-sm focus:ring-2 focus:ring-primary/40 ${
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
            value={data.target_titles ?? []}
            onChange={(v) => onChange({ target_titles: v })}
            placeholder="Add title..."
          />
        </div>
        <div>
          <label className="block text-[10px] font-bold text-outline uppercase tracking-wider mb-1">
            Target Industries <span className="text-outline/70 text-[9px]">(optional)</span>
          </label>
          <TagInput
            value={data.target_industries ?? []}
            onChange={(v) => onChange({ target_industries: v })}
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
                  checked={(data.seniority_level ?? "IC") === s}
                  onChange={() => onChange({ seniority_level: s })}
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
                  checked={(data.employment_type ?? "Full-time") === e}
                  onChange={() => onChange({ employment_type: e })}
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
            value={data.preferred_tone ?? "Formal"}
            onChange={(v) => onChange({ preferred_tone: v })}
            options={TONES.map((t) => ({ value: t, label: t }))}
          />
        </div>
        <div>
          <label className="block text-[10px] font-bold text-outline uppercase tracking-wider mb-1">
            Max Bullets Per Role <span className="text-outline/70 text-[9px]">(1–10)</span>
          </label>
          <input
            type="number"
            min={1}
            max={10}
            value={data.max_bullets_per_role ?? 5}
            onChange={(e) =>
              onChange({ max_bullets_per_role: parseInt(e.target.value) || 5 })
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
            Skills to Emphasise
          </label>
          <TagInput
            value={data.emphasis_skills ?? []}
            onChange={(v) => onChange({ emphasis_skills: v })}
            placeholder="Add skill..."
          />
        </div>
        <div>
          <label className="block text-[10px] font-bold text-outline uppercase tracking-wider mb-1">
            Exclusions
          </label>
          <TagInput
            value={data.exclusions ?? []}
            onChange={(v) => onChange({ exclusions: v })}
            placeholder="Add exclusion..."
          />
        </div>
      </div>
      <div className="flex justify-end pt-4">
        <button
          onClick={handleNext}
          className="px-6 py-2.5 bg-gradient-to-br from-primary to-primary-container text-white rounded-xl font-semibold shadow-cta disabled:opacity-50"
        >
          Next
        </button>
      </div>
    </div>
  );
}
