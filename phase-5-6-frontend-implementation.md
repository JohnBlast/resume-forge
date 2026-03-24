# Phase 5–6: Frontend Implementation — ResumeForge

> **Prerequisite:** Phases 2–4 must be complete before wiring (Phase 6). Phase 5 can be built with mock data if backend is not ready, but all API integration requires working endpoints.

### Implementation Status (March 2026)

Phase 5–6 is **implemented**. Dashboard, Bullet Bank, Skills Bank, Settings, Application Workspace (JD + Editor with Edit/Preview modes, floating tab bar) exist and are wired to the backend. **Onboarding removed** — profile creation/editing, Import Bullets, Skills, and Template are in Settings → Profile. Editor has maximized layout (flex-1, viewport-filling preview). See `PROJECT_STATUS.md` for full current state and §13 for gaps (HR quick-swap, AI cut suggestions, etc.).

---

## Design System: "The Architectural Editor"

The UI follows an IDE-meets-editorial aesthetic: high-precision data management on the left, expansive editor canvas on the right. The design system is defined in `stitch-exports/DESIGN.md` and `stitch-exports/code.html` — these files are **design reference only** and must not be imported into the app.

### Design Principles

These rules apply to every component. Cursor must follow them when building UI:

1. **No-Line Rule:** Do not use `border` to separate major UI sections. Use background color shifts between surface tiers instead (e.g., `bg-surface-container-low` panel on a `bg-surface` background). The only exception is the "ghost border" — `outline-variant` at 20% opacity — when a divider is essential for accessibility.
2. **Tonal Layering over Shadows:** Create depth by nesting surface tiers (`surface` > `surface-container-low` > `surface-container-lowest`). Reserve box-shadows for floating/dragging states only, and always tint them with the navy base color (`rgba(17, 28, 45, 0.06)`), never pure black.
3. **Dual-Font Strategy:** Manrope for headlines and display text (geometric, modern). Inter for body text, labels, and data (legible at small sizes). Use `text-[10px] font-bold uppercase tracking-widest` for metadata labels — this "whispered" style keeps dense interfaces from feeling crowded.
4. **CTA Gradient:** Primary buttons use a subtle 135-degree gradient from `primary` (#0058be) to `primary-container` (#2170e4) with `shadow-lg shadow-primary/20`.
5. **Glass Panels:** Floating overlays (formatting toolbars, tooltips) use `bg-surface-variant/70 backdrop-blur-[12px]`.
6. **3-Panel Workspace Layout:** Sidebar 20%, controls/input 35% (dense), editor/preview 45% (generous whitespace). Information flows left-to-right from navigation to micro-editing to macro-preview.

### Reference Components from Design Library

The file `stitch-exports/code.html` contains production-ready HTML/Tailwind patterns for these components. Copy the relevant markup patterns (not the full page) when building each component:

- **ATS Score Rings** (SVG circular progress, 3 states: red < 50, amber 50-75, green > 75)
- **Confidence Bars** (thin `h-1.5` progress bars with percentage labels, used for NLI scores and skill match)
- **Tag Input** (chips with close buttons inside a bordered container, with inline text input)
- **Textarea with Counter** (character count in monospace, validation error below)
- **File Dropzone** (dashed border idle state, green success state with filename and delete button)
- **Inline Alerts** (info: blue left border + blue-50 bg; warning: amber left border + amber-50 bg)
- **Floating Toast** (dark `bg-inverse-surface` with icon and close button)
- **Rich Text Editor Toolbar** (icon buttons with dividers, active state uses `bg-primary text-white`, "AI IMPROVE" button)
- **Data Table** (surface-container-low header, alternating row backgrounds, hover with `bg-primary/5`, status badges, pagination)
- **Tooltips** (dark `bg-[#1e293b]` with arrow, appears on hover via CSS group)
- **Sidebar Navigation** (dark `bg-[#1e293b]`, active state: `bg-blue-600/15 text-white border-l-4 border-blue-500`)

### What to Ignore from Stitch Export

Stitch hallucinated several elements that are out of scope for ResumeForge v1. Do NOT implement:

- "Upgrade to Pro" button (no paid tiers — single-user local app)
- User avatar / profile photo in top bar (no authentication in v1)
- Notifications bell icon (no notification system)
- "Help Center" and "Log Out" links (no auth, no hosted help)
- Search bar in top header (use per-page search where needed)
- "My Resumes", "Cover Letters", "AI Optimizer" nav labels (wrong — use Dashboard, Bullet Bank, Skills Bank, Settings)
- Sparkline charts / "Application Trends" (not in PRD)
- "Architect Edition" subtitle (just "ResumeForge")

---

## Phase 5: Frontend Build

### Step 1: Install Dependencies

Add the following packages to `frontend/package.json`:

```bash
npm install @tiptap/react @tiptap/starter-kit @tiptap/extension-placeholder @tiptap/pm @hello-pangea/dnd react-hot-toast lucide-react clsx
```

- `@tiptap/react` + `@tiptap/starter-kit` + `@tiptap/extension-placeholder` + `@tiptap/pm`: Rich text editor for the inline resume editor
- `@hello-pangea/dnd`: Drag-and-drop for Kanban board
- `react-hot-toast`: Toast notifications
- `lucide-react`: Icon library (lightweight, tree-shakeable)
- `clsx`: Conditional className utility

### Step 2: Tailwind Configuration

Update `frontend/tailwind.config.js` with the design system tokens derived from the Stitch design library:

```js
/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        // Primary action palette
        primary: "#0058be",
        "primary-container": "#2170e4",
        "primary-fixed": "#d8e2ff",
        "primary-fixed-dim": "#adc6ff",
        "on-primary": "#ffffff",
        "on-primary-fixed": "#001a42",

        // Surfaces (tonal layering — use these instead of borders)
        surface: "#f9f9ff",
        "surface-container-lowest": "#ffffff",
        "surface-container-low": "#f0f3ff",
        "surface-container": "#e7eeff",
        "surface-container-high": "#dee8ff",
        "surface-container-highest": "#d8e3fb",
        "surface-dim": "#cfdaf2",
        "surface-variant": "#d8e3fb",
        "surface-tint": "#005ac2",

        // Text on surfaces
        "on-surface": "#111c2d",
        "on-surface-variant": "#424754",
        "on-background": "#111c2d",

        // Sidebar / inverse
        "inverse-surface": "#263143",
        "inverse-on-surface": "#ecf1ff",
        "inverse-primary": "#adc6ff",

        // Outlines (use sparingly — ghost borders at 20% opacity)
        outline: "#727785",
        "outline-variant": "#c2c6d6",

        // Secondary
        secondary: "#495e8a",
        "secondary-container": "#b6ccff",

        // Semantic status
        error: "#ba1a1a",
        "error-container": "#ffdad6",
        "on-error": "#ffffff",

        // Checker traffic lights
        checker: {
          pass: "#22c55e",
          warn: "#eab308",
          fail: "#ef4444",
        },
      },
      fontFamily: {
        headline: ["Manrope", "system-ui", "sans-serif"],
        body: ["Inter", "system-ui", "sans-serif"],
        sans: ["Inter", "system-ui", "sans-serif"],
        mono: ["JetBrains Mono", "Fira Code", "monospace"],
      },
      borderRadius: {
        DEFAULT: "0.125rem",
        lg: "0.25rem",
        xl: "0.5rem",
        "2xl": "1rem",
        "3xl": "1.5rem",
        full: "0.75rem",
      },
      boxShadow: {
        "tonal": "0 10px 30px rgba(17, 28, 45, 0.06)",
        "cta": "0 10px 15px -3px rgba(0, 88, 190, 0.2)",
      },
    },
  },
  plugins: [],
};
```

Update `frontend/index.html` to load both fonts:
```html
<link rel="preconnect" href="https://fonts.googleapis.com" />
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
<link href="https://fonts.googleapis.com/css2?family=Manrope:wght@400;500;600;700;800&family=Inter:wght@300;400;500;600;700&display=swap" rel="stylesheet" />
```

Update `frontend/src/index.css` with base styles:
```css
@tailwind base;
@tailwind components;
@tailwind utilities;

body {
  margin: 0;
  font-family: "Inter", system-ui, -apple-system, BlinkMacSystemFont, sans-serif;
  -webkit-font-smoothing: antialiased;
  background-color: #f9f9ff;
  color: #111c2d;
}

h1, h2, h3, .font-headline {
  font-family: "Manrope", system-ui, sans-serif;
}

/* Glass panel utility — use on floating overlays */
.glass-panel {
  background: rgba(216, 227, 251, 0.7);
  backdrop-filter: blur(12px);
}
```

### Step 3: TypeScript Types

Create `frontend/src/types/` with types matching the backend schemas exactly.

**`frontend/src/types/profile.ts`**
```typescript
export interface UserProfile {
  profile_id: string;
  full_name: string;
  location: string | null;
  email: string | null;
  phone: string | null;
  linkedin_url: string | null;
  target_titles: string[];
  target_industries: string[];
  seniority_level: string;
  employment_type: string;
  emphasis_skills: string[];
  exclusions: string[];
  preferred_tone: string;
  max_bullets_per_role: number;
  page_limit: number;
  primary_export_format: string;
  static_prompt: string | null;
  created_at: string;
  updated_at: string;
}

export interface UserProfileCreate {
  profile_id: string;
  full_name: string;
  location?: string | null;
  email?: string | null;
  phone?: string | null;
  linkedin_url?: string | null;
  target_titles?: string[];
  target_industries?: string[];
  seniority_level?: string;
  employment_type?: string;
  emphasis_skills?: string[];
  exclusions?: string[];
  preferred_tone?: string;
  max_bullets_per_role?: number;
  page_limit?: number;
  primary_export_format?: string;
  static_prompt?: string | null;
}

export type UserProfileUpdate = Partial<Omit<UserProfile, "profile_id" | "created_at" | "updated_at">>;
```

**`frontend/src/types/bulletBank.ts`**
```typescript
export interface BulletBankEntry {
  bullet_id: string;
  company: string;
  job_title: string;
  date_range_start: string | null;
  date_range_end: string | null;
  bullet_text: string;
  early_career: boolean;
  import_source: string;
  created_at: string;
  updated_at: string;
}

export interface BulletBankEntryCreate {
  bullet_id: string;
  company: string;
  job_title: string;
  date_range_start?: string | null;
  date_range_end?: string | null;
  bullet_text: string;
  early_career?: boolean;
  import_source?: string;
}

export type BulletBankEntryUpdate = Partial<Omit<BulletBankEntry, "bullet_id" | "import_source" | "created_at" | "updated_at">>;

export interface BulletBankImportResult {
  imported_count: number;
  rejected_count: number;
  errors: Array<{ row: number; message: string }>;
}
```

**`frontend/src/types/skillsBank.ts`**
```typescript
export interface SkillsBankEntry {
  skill_id: string;
  skill_name: string;
  category: string;
  created_at: string;
  updated_at: string;
}

export interface SkillsBankEntryCreate {
  skill_id: string;
  skill_name: string;
  category: string;
}

export type SkillsBankEntryUpdate = Partial<Omit<SkillsBankEntry, "skill_id" | "created_at" | "updated_at">>;
```

**`frontend/src/types/application.ts`**
```typescript
export type ApplicationStatus = "draft" | "applied" | "interview" | "rejected";

export interface Application {
  application_id: string;
  company_name: string;
  role_title: string;
  status: ApplicationStatus;
  latest_hr_score: number | null;
  latest_ats_score: number | null;
  created_at: string;
  updated_at: string;
}

export interface ApplicationCreate {
  company_name: string;
  role_title: string;
}

export type ApplicationUpdate = Partial<Omit<Application, "application_id" | "created_at" | "updated_at">>;

export interface SelectedBullet {
  selected_bullet_id: string;
  source_bullet_id: string;
  role_company: string;
  role_title: string;
  original_text: string;
  rewritten_text: string;
  relevance_score: number | null;
  display_mode: "expanded" | "condensed";
  matched_jd_requirements: string[];
  checker_status?: "pass" | "fail" | "dismissed" | null;
  checker_flag_reason?: string | null;
  nli_entailment_score?: number | null;
}

export interface CompetencyCategory {
  category: string;
  skills: string[];
  omitted: boolean;
}

export interface RelevanceRanking {
  bullet_id: string;
  relevance_score: number;
  selected_by_ai: boolean;
}

export interface ATSResult {
  score: number;
  matched_keywords: string[];
  missing_keywords: string[];
  keyword_locations?: Record<string, string[]> | null;
}

export interface ExtractedJDRequirements {
  explicit_requirements: string[];
  implicit_requirements: string[];
  key_skills: string[];
  seniority_signals: string[];
  extracted_keywords: string[];
}

export interface GenerateRequest {
  jd_text: string;
  dynamic_prompt?: string | null;
}

export interface GenerateResponse {
  version_id: string;
  version_number: number;
  extracted_jd_requirements: ExtractedJDRequirements;
  summary: string;
  selected_bullets: SelectedBullet[];
  competencies: CompetencyCategory[];
  role_display_modes: Record<string, string>;
  condensed_lines: Record<string, string>;
  relevance_rankings: RelevanceRanking[];
  ats_score: ATSResult | null;
}

export interface ApplicationVersion {
  version_id: string;
  application_id: string;
  version_number: number;
  trigger: "generation" | "manual_save";
  summary_text: string | null;
  role_display_modes: Record<string, string>;
  condensed_lines: Record<string, string>;
  checker_results: CheckerResponse | null;
  nli_scores: Record<string, number> | null;
  ats_score: number | null;
  created_at: string;
  selected_bullets: SelectedBullet[];
  competencies?: CompetencyCategory[];
  relevance_rankings?: RelevanceRanking[];
  hr_report?: HRReport | null;
}
```

**`frontend/src/types/checker.ts`**
```typescript
export interface BulletCheckResult {
  selected_bullet_id: string;
  status: "pass" | "fail";
  reasoning: string | null;
  flag_reason: string | null;
  rule_violated: string | null;
}

export interface NLIResult {
  selected_bullet_id: string;
  entailment_score: number;
  confidence_level: "high" | "low_confidence" | "likely_drift";
}

export interface CombinedFlag {
  selected_bullet_id: string;
  llm_status: string;
  nli_score: number | null;
  severity: "high" | "medium" | "low";
  action_required: boolean;
}

export interface CheckerResponse {
  llm_results: BulletCheckResult[];
  nli_results: NLIResult[];
  combined_flags: CombinedFlag[];
  summary_results: Record<string, unknown>[];
  competency_results: Record<string, unknown>[];
  overall_pass: boolean;
}
```

**`frontend/src/types/hrReport.ts`**
```typescript
export interface HRReportGap {
  jd_requirement: string;
  resume_status: string;
  matching_bank_bullet_id?: string | null;
}

export interface HRReportRecommendation {
  action: string;
  target_bullet_id?: string | null;
  suggested_bank_bullet_id?: string | null;
  priority: "high" | "medium" | "low";
}

export interface HRReport {
  report_id: string;
  version_id: string;
  overall_score: number;
  category_scores: Record<string, number>;
  gaps: HRReportGap[];
  recommendations: HRReportRecommendation[];
  overall_recommendation: "apply_as_is" | "apply_with_revisions" | "significant_gaps";
  recommendation_rationale?: string | null;
  created_at: string;
}
```

**`frontend/src/types/fewShot.ts`**
```typescript
export interface FewShotExample {
  example_id: string;
  profile_id: string;
  weak_bullet: string;
  strong_bullet: string;
  created_at: string;
  updated_at: string;
}

export interface FewShotExampleCreate {
  example_id: string;
  weak_bullet: string;
  strong_bullet: string;
}

export type FewShotExampleUpdate = Partial<Pick<FewShotExample, "weak_bullet" | "strong_bullet">>;
```

**`frontend/src/types/resumeTemplate.ts`**
```typescript
export interface ResumeTemplate {
  template_id: string;
  profile_id: string;
  file_path: string;
  parsed_sections: string[];
  ai_writable_sections: string[];
  static_sections: string[];
  declared_fonts: string[];
  uploaded_at: string;
}
```

**`frontend/src/types/index.ts`** — Re-export all types:
```typescript
export * from "./profile";
export * from "./bulletBank";
export * from "./skillsBank";
export * from "./application";
export * from "./checker";
export * from "./hrReport";
export * from "./fewShot";
export * from "./resumeTemplate";
```

### Step 4: API Client

Create `frontend/src/api/client.ts` — a typed Axios wrapper:

```typescript
import axios, { AxiosError } from "axios";

export const api = axios.create({
  baseURL: "/api",
  headers: { "Content-Type": "application/json" },
});

api.interceptors.response.use(
  (response) => response,
  (error: AxiosError<{ error: string; detail?: string }>) => {
    const message = error.response?.data?.error || error.message;
    return Promise.reject(new Error(message));
  }
);
```

Create one API module per domain. Each module exports functions that return typed data. These are consumed by React Query hooks.

**`frontend/src/api/profile.ts`**
```typescript
import { api } from "./client";
import type { UserProfile, UserProfileCreate, UserProfileUpdate } from "@/types";

export const profileApi = {
  get: () => api.get<UserProfile>("/profile").then((r) => r.data),
  create: (data: UserProfileCreate) => api.post<UserProfile>("/profile", data).then((r) => r.data),
  update: (data: UserProfileUpdate) => api.patch<UserProfile>("/profile", data).then((r) => r.data),
};
```

**`frontend/src/api/bulletBank.ts`**
```typescript
import { api } from "./client";
import type { BulletBankEntry, BulletBankEntryCreate, BulletBankEntryUpdate, BulletBankImportResult } from "@/types";

export const bulletBankApi = {
  list: () => api.get<BulletBankEntry[]>("/bullet-bank").then((r) => r.data),
  get: (id: string) => api.get<BulletBankEntry>(`/bullet-bank/${id}`).then((r) => r.data),
  create: (data: BulletBankEntryCreate) => api.post<BulletBankEntry>("/bullet-bank", data).then((r) => r.data),
  update: (id: string, data: BulletBankEntryUpdate) => api.patch<BulletBankEntry>(`/bullet-bank/${id}`, data).then((r) => r.data),
  delete: (id: string) => api.delete(`/bullet-bank/${id}`),
  import: (file: File) => {
    const form = new FormData();
    form.append("file", file);
    return api.post<BulletBankImportResult>("/bullet-bank/import", form, {
      headers: { "Content-Type": "multipart/form-data" },
    }).then((r) => r.data);
  },
  downloadTemplate: () => api.get("/bullet-bank/template", { responseType: "blob" }).then((r) => r.data),
};
```

**`frontend/src/api/skillsBank.ts`**
```typescript
import { api } from "./client";
import type { SkillsBankEntry, SkillsBankEntryCreate, SkillsBankEntryUpdate } from "@/types";

export const skillsBankApi = {
  list: () => api.get<SkillsBankEntry[]>("/skills-bank").then((r) => r.data),
  create: (data: SkillsBankEntryCreate) => api.post<SkillsBankEntry>("/skills-bank", data).then((r) => r.data),
  update: (id: string, data: SkillsBankEntryUpdate) => api.patch<SkillsBankEntry>(`/skills-bank/${id}`, data).then((r) => r.data),
  delete: (id: string) => api.delete(`/skills-bank/${id}`),
};
```

**`frontend/src/api/applications.ts`**
```typescript
import { api } from "./client";
import type {
  Application,
  ApplicationCreate,
  ApplicationUpdate,
  ApplicationVersion,
  GenerateRequest,
  GenerateResponse,
  CheckerResponse,
  HRReport,
  ATSResult,
} from "@/types";

export const applicationsApi = {
  list: () => api.get<Application[]>("/applications").then((r) => r.data),
  get: (id: string) => api.get<Application>(`/applications/${id}`).then((r) => r.data),
  create: (data: ApplicationCreate) => api.post<Application>("/applications", data).then((r) => r.data),
  update: (id: string, data: ApplicationUpdate) => api.patch<Application>(`/applications/${id}`, data).then((r) => r.data),
  delete: (id: string) => api.delete(`/applications/${id}`),

  // Versions
  listVersions: (appId: string) =>
    api.get<ApplicationVersion[]>(`/applications/${appId}/versions`).then((r) => r.data),
  getVersion: (appId: string, versionId: string) =>
    api.get<ApplicationVersion>(`/applications/${appId}/versions/${versionId}`).then((r) => r.data),

  // Generation
  generate: (appId: string, data: GenerateRequest) =>
    api.post<GenerateResponse>(`/applications/${appId}/generate`, data).then((r) => r.data),

  // Checker
  check: (appId: string, versionId: string) =>
    api.post<CheckerResponse>(`/applications/${appId}/versions/${versionId}/check`).then((r) => r.data),

  // HR Review
  review: (appId: string, versionId: string) =>
    api.post<HRReport>(`/applications/${appId}/versions/${versionId}/review`).then((r) => r.data),

  // ATS Score
  getATSScore: (appId: string, versionId: string) =>
    api.get<ATSResult>(`/applications/${appId}/versions/${versionId}/ats-score`).then((r) => r.data),

  // Export
  export: (appId: string, versionId: string, format: "docx" | "pdf") =>
    api.post(`/applications/${appId}/versions/${versionId}/export`, { format }, { responseType: "blob" }).then((r) => r.data),

  // Save version (manual save from editor)
  saveVersion: (appId: string, data: { summary_text: string; selected_bullets: unknown[]; competencies: unknown[] }) =>
    api.post<ApplicationVersion>(`/applications/${appId}/versions`, data).then((r) => r.data),
};
```

**`frontend/src/api/fewShot.ts`**
```typescript
import { api } from "./client";
import type { FewShotExample, FewShotExampleCreate, FewShotExampleUpdate } from "@/types";

export const fewShotApi = {
  list: () => api.get<FewShotExample[]>("/few-shot-examples").then((r) => r.data),
  create: (data: FewShotExampleCreate) => api.post<FewShotExample>("/few-shot-examples", data).then((r) => r.data),
  update: (id: string, data: FewShotExampleUpdate) => api.patch<FewShotExample>(`/few-shot-examples/${id}`, data).then((r) => r.data),
  delete: (id: string) => api.delete(`/few-shot-examples/${id}`),
};
```

**`frontend/src/api/resumeTemplate.ts`**
```typescript
import { api } from "./client";
import type { ResumeTemplate } from "@/types";

export const resumeTemplateApi = {
  get: () => api.get<ResumeTemplate>("/resume-template").then((r) => r.data),
  upload: (file: File) => {
    const form = new FormData();
    form.append("file", file);
    return api.post<ResumeTemplate>("/resume-template", form, {
      headers: { "Content-Type": "multipart/form-data" },
    }).then((r) => r.data);
  },
  delete: () => api.delete("/resume-template"),
};
```

**`frontend/src/api/config.ts`**
```typescript
import { api } from "./client";

export interface AppConfig {
  page_limit_options: number[];
  supported_export_formats: string[];
}

export const configApi = {
  get: () => api.get<AppConfig>("/config").then((r) => r.data),
};
```

**`frontend/src/api/index.ts`** — Re-export:
```typescript
export { profileApi } from "./profile";
export { bulletBankApi } from "./bulletBank";
export { skillsBankApi } from "./skillsBank";
export { applicationsApi } from "./applications";
export { fewShotApi } from "./fewShot";
export { resumeTemplateApi } from "./resumeTemplate";
export { configApi } from "./config";
```

### Step 5: React Query Hooks

Create `frontend/src/hooks/` with one file per domain. Each hook wraps the API client with React Query for caching, loading states, and mutations.

**`frontend/src/hooks/useProfile.ts`**
```typescript
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { profileApi } from "@/api";
import type { UserProfileCreate, UserProfileUpdate } from "@/types";

export function useProfile() {
  return useQuery({ queryKey: ["profile"], queryFn: profileApi.get });
}

export function useCreateProfile() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (data: UserProfileCreate) => profileApi.create(data),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["profile"] }),
  });
}

export function useUpdateProfile() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (data: UserProfileUpdate) => profileApi.update(data),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["profile"] }),
  });
}
```

Follow the same pattern for all domains:
- `useBulletBank.ts` — `useBulletBank()`, `useCreateBullet()`, `useUpdateBullet()`, `useDeleteBullet()`, `useImportBullets()`
- `useSkillsBank.ts` — `useSkillsBank()`, `useCreateSkill()`, `useUpdateSkill()`, `useDeleteSkill()`
- `useApplications.ts` — `useApplications()`, `useApplication(id)`, `useCreateApplication()`, `useUpdateApplication()`, `useDeleteApplication()`, `useApplicationVersions(appId)`, `useGenerate(appId)`, `useCheck(appId, versionId)`, `useReview(appId, versionId)`, `useATSScore(appId, versionId)`, `useExport(appId, versionId)`
- `useFewShot.ts` — `useFewShotExamples()`, `useCreateFewShot()`, `useUpdateFewShot()`, `useDeleteFewShot()`
- `useResumeTemplate.ts` — `useResumeTemplate()`, `useUploadTemplate()`, `useDeleteTemplate()`

All mutation hooks should call `toast.success()` or `toast.error()` from `react-hot-toast` in their `onSuccess`/`onError` callbacks.

### Step 6: Zustand Stores

Create `frontend/src/stores/` for UI-only state (not server data — that's React Query).

**`frontend/src/stores/uiStore.ts`**
```typescript
import { create } from "zustand";

interface UIState {
  sidebarCollapsed: boolean;
  toggleSidebar: () => void;

  dashboardView: "kanban" | "list";
  setDashboardView: (view: "kanban" | "list") => void;

  activeWorkspaceTab: "curate" | "checker" | "hr-report" | "export";
  setActiveWorkspaceTab: (tab: UIState["activeWorkspaceTab"]) => void;

  onboardingStep: number;
  setOnboardingStep: (step: number) => void;
}

export const useUIStore = create<UIState>((set) => ({
  sidebarCollapsed: false,
  toggleSidebar: () => set((s) => ({ sidebarCollapsed: !s.sidebarCollapsed })),

  dashboardView: "kanban",
  setDashboardView: (view) => set({ dashboardView: view }),

  activeWorkspaceTab: "curate",
  setActiveWorkspaceTab: (tab) => set({ activeWorkspaceTab: tab }),

  onboardingStep: 0,
  setOnboardingStep: (step) => set({ onboardingStep: step }),
}));
```

**`frontend/src/stores/editorStore.ts`**
```typescript
import { create } from "zustand";
import type { SelectedBullet, CompetencyCategory } from "@/types";

interface EditorState {
  summaryText: string;
  setSummaryText: (text: string) => void;

  bullets: SelectedBullet[];
  setBullets: (bullets: SelectedBullet[]) => void;
  updateBullet: (id: string, updates: Partial<SelectedBullet>) => void;

  competencies: CompetencyCategory[];
  setCompetencies: (cats: CompetencyCategory[]) => void;

  roleDisplayModes: Record<string, string>;
  setRoleDisplayModes: (modes: Record<string, string>) => void;
  toggleRoleDisplay: (company: string) => void;

  isDirty: boolean;
  setDirty: (dirty: boolean) => void;
}

export const useEditorStore = create<EditorState>((set) => ({
  summaryText: "",
  setSummaryText: (text) => set({ summaryText: text, isDirty: true }),

  bullets: [],
  setBullets: (bullets) => set({ bullets }),
  updateBullet: (id, updates) =>
    set((s) => ({
      bullets: s.bullets.map((b) => (b.selected_bullet_id === id ? { ...b, ...updates } : b)),
      isDirty: true,
    })),

  competencies: [],
  setCompetencies: (cats) => set({ competencies: cats }),

  roleDisplayModes: {},
  setRoleDisplayModes: (modes) => set({ roleDisplayModes: modes }),
  toggleRoleDisplay: (company) =>
    set((s) => ({
      roleDisplayModes: {
        ...s.roleDisplayModes,
        [company]: s.roleDisplayModes[company] === "expanded" ? "condensed" : "expanded",
      },
      isDirty: true,
    })),

  isDirty: false,
  setDirty: (dirty) => set({ isDirty: dirty }),
}));
```

### Step 7: Routing

Update `frontend/src/main.tsx` to add React Router:

```typescript
import React from "react";
import ReactDOM from "react-dom/client";
import { BrowserRouter } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { Toaster } from "react-hot-toast";
import App from "./App";
import "./index.css";

const queryClient = new QueryClient({
  defaultOptions: {
    queries: { staleTime: 1000 * 60, retry: 1 },
  },
});

ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <BrowserRouter>
      <QueryClientProvider client={queryClient}>
        <App />
        <Toaster position="bottom-right" />
      </QueryClientProvider>
    </BrowserRouter>
  </React.StrictMode>
);
```

Replace `frontend/src/App.tsx` with the router:

```typescript
import { Routes, Route, Navigate } from "react-router-dom";
import { useProfile } from "@/hooks/useProfile";
import AppShell from "@/components/layout/AppShell";
import OnboardingWizard from "@/components/onboarding/OnboardingWizard";
import Dashboard from "@/components/dashboard/Dashboard";
import BulletBankPage from "@/components/bank/BulletBankPage";
import SkillsBankPage from "@/components/bank/SkillsBankPage";
import SettingsPage from "@/components/settings/SettingsPage";
import ApplicationWorkspace from "@/components/application/ApplicationWorkspace";

function App() {
  const { data: profile, isLoading, error } = useProfile();

  if (isLoading) {
    return (
      <div className="min-h-screen bg-surface flex items-center justify-center">
        <div className="animate-spin h-8 w-8 border-4 border-primary border-t-transparent rounded-full" />
      </div>
    );
  }

  if (error || !profile) {
    return <OnboardingWizard />;
  }

  return (
    <AppShell>
      <Routes>
        <Route path="/" element={<Dashboard />} />
        <Route path="/bullet-bank" element={<BulletBankPage />} />
        <Route path="/skills-bank" element={<SkillsBankPage />} />
        <Route path="/settings" element={<SettingsPage />} />
        <Route path="/applications/:applicationId" element={<ApplicationWorkspace />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </AppShell>
  );
}

export default App;
```

Logic: if no profile exists (404 from `/api/profile`), show onboarding. Otherwise, show the app shell with routes.

### Step 8: Component Hierarchy

Build components in this order. Each component file should be created in the directory shown. Use the Stitch exports as visual reference for layout and Tailwind classes.

#### 8.1 Layout (`frontend/src/components/layout/`)

**`AppShell.tsx`** — The main layout wrapper.
- Dark sidebar on the left (`bg-[#1e293b]`, `w-64`, collapsible to `w-16`)
- Logo area at top: icon in `bg-primary-container rounded` + "RESUMEFORGE" in `text-white font-extrabold tracking-widest uppercase text-xs`
- Navigation links: Dashboard (`/`), Bullet Bank (`/bullet-bank`), Skills Bank (`/skills-bank`), Settings (`/settings`)
- Use `lucide-react` icons: `LayoutDashboard`, `FileText`, `Lightbulb`, `Settings`
- Default link style: `text-slate-400 hover:text-slate-100 py-3 px-6 flex items-center gap-3 hover:bg-slate-800 transition-all duration-200`
- Active link style: `bg-blue-600/15 text-white border-l-4 border-blue-500 py-3 px-6 flex items-center gap-3` (from design library)
- Active link detection via `useLocation()` from react-router-dom
- Main content area on the right with `children` prop
- Top bar: `bg-slate-50/80 backdrop-blur-md` sticky header with breadcrumbs (current section name). No user avatar, no notifications, no search — just breadcrumbs.
- Do NOT include: "Upgrade to Pro", user avatar, notifications, help center, logout (all out of scope for v1)

**`Sidebar.tsx`** — Extracted sidebar component used by AppShell.

#### 8.2 Onboarding (`frontend/src/components/onboarding/`)

**`OnboardingWizard.tsx`** — Full-screen multi-step wizard (not inside AppShell). Background: `bg-surface min-h-screen`.
- Step indicator at top using the design library "Thread & Pearl" pattern: a thin `outline-variant` line connecting `primary` dots. Completed steps glow with a `shadow-[0_0_4px] shadow-primary` effect. 4 steps: Profile, Import Bullets, Skills, Template.
- Manages step state via `useUIStore().onboardingStep`
- Back button: ghost style (no border, `hover:bg-surface-container-highest`). Next/Finish button: gradient CTA (`bg-gradient-to-br from-primary to-primary-container text-white rounded-xl shadow-cta`)
- On final step completion, calls `useCreateProfile()` then navigates to `/`

**`ProfileForm.tsx`** — Step 1. All profile fields from `UserProfileCreate`. Tag inputs for `target_titles`, `target_industries`, `emphasis_skills`, `exclusions`. Radio groups for `seniority_level` and `employment_type`. Dropdown for `preferred_tone`. Number inputs for `max_bullets_per_role` and `page_limit`.

**`ImportStep.tsx`** — Step 2. Two cards: Excel/CSV import (with download template link and file dropzone) and Resume Parse (DOCX/PDF dropzone). Shows import results with success/error counts. Uses `useImportBullets()` mutation.

**`SkillsStep.tsx`** — Step 3. Simplified skills bank interface for initial setup. Add skill with category. Shows current skills grouped by category as chips.

**`TemplateStep.tsx`** — Step 4. DOCX upload dropzone using the design library dropzone pattern (dashed idle state, green success state with filename). Shows font validation result: pass uses the emerald success state, fail uses an error alert (`text-rose-500` with specific unsupported font names listed). Uses `useUploadTemplate()` mutation.

#### 8.3 Dashboard (`frontend/src/components/dashboard/`)

**`Dashboard.tsx`** — Container with view toggle (Kanban/List), search, and "New Application" button. Uses `useApplications()` hook. Filters applications by search term.

**`KanbanBoard.tsx`** — Four columns: Draft, Applied, Interview, Rejected. Uses `@hello-pangea/dnd` for drag-and-drop between columns. On drop, calls `useUpdateApplication()` to change status. Each column renders `ApplicationCard` components.

**`ListView.tsx`** — Sortable table with columns: Company, Role, Status, ATS Score, HR Score, Last Updated. Status column is a dropdown that triggers `useUpdateApplication()`. Sortable by clicking column headers.

**`ApplicationCard.tsx`** — Card component used in both Kanban and as reference. Container: `bg-surface-container-lowest rounded-2xl p-4 shadow-tonal` (tonal layering — white card on light background, no border). Shows company name (bold, `font-headline`), role title, ATS score using the small circular ring pattern from the design library, HR score badge, date in `text-[10px] text-outline`. Yellow "Still active?" badge (`bg-amber-50 text-amber-600 border border-amber-100`) if `updated_at` is > 14 days ago. Clicking navigates to `/applications/:id`.

**`NewApplicationModal.tsx`** — Modal with Company Name and Role Title inputs. On submit, calls `useCreateApplication()` then navigates to the new application workspace.

#### 8.4 Application Workspace (`frontend/src/components/application/`)

This is the most complex screen. It is a 3-panel layout.

**`ApplicationWorkspace.tsx`** — Container component. Reads `applicationId` from URL params. Fetches application and latest version data. Initializes `useEditorStore` with version data. Manages the 3-panel layout following the design library's "progressive density" approach:
- Left panel (controls, ~35%): `bg-surface-container-low` — dense inputs and version history
- Center panel (editor, ~45%): `bg-surface-container-lowest` (white) — generous whitespace for the resume canvas
- Right panel (analysis tabs, 320px fixed): `bg-surface-container-low` — curate, checker, HR report, export
- Panels separated by tonal contrast (no borders per the No-Line Rule). Use CSS grid: `grid-cols-[minmax(280px,35%)_1fr_320px]`

**`JDInput.tsx`** — Left panel top section. Textarea for JD (`bg-surface-container-lowest border-none rounded-xl` per form pattern) with live word count in `text-[10px] font-mono text-outline`. Warning if < 50 words uses the amber inline alert pattern from the design library. Collapsible "Dynamic Prompt" section with textarea. "Generate" button: full-width gradient CTA (`bg-gradient-to-br from-primary to-primary-container text-white rounded-xl font-semibold shadow-cta`). Loading state: info inline alert with phased text ("Extracting requirements..." → "Generating resume..." → "Computing ATS score...").

**`VersionHistory.tsx`** — Left panel bottom section. Scrollable list of versions. Each shows version number, trigger type (Generated/Manual save), relative timestamp. Active version highlighted. Clicking loads that version into the editor store.

**`Editor.tsx`** — Center panel. TipTap editor instance. Editor container: `bg-white rounded-2xl` with `border border-outline-variant/20 shadow-sm`. Toolbar follows the design library rich text editor pattern: `bg-surface-container-low px-4 py-2 flex items-center gap-1 border-b border-outline-variant/10` with icon buttons (active state: `bg-primary text-white rounded`), dividers (`w-px h-4 bg-outline-variant/30`), and an "AI IMPROVE" button (`px-3 py-1 bg-white border border-outline-variant/20 rounded-md text-[10px] font-bold`). Sections:
- **Summary**: Editable paragraph. Source: `summaryText` from editor store.
- **Experience roles**: Grouped by company/role. Each role has a header (company, title, date range) and bullet points. Each bullet shows:
  - Colored dot on left (green = pass, yellow = low confidence, red = fail) based on checker status
  - NLI confidence bar on right (thin horizontal bar, color based on score: green > 0.7, yellow 0.5-0.7, red < 0.5)
  - On hover: tooltip showing source bank bullet text (citation)
  - If checker flag: red flag icon with tooltip showing flag reason
  - "Dismiss" button on flagged bullets
- **Competencies**: Editable skills grouped by category. Omitted categories shown grayed with "AI recommends omitting" label and toggle to include.
- Static sections shown as read-only blocks with "AI will not modify" label.
- Diff view: additions in green background, removals in red strikethrough (compare `rewritten_text` vs `original_text`).
- Page length indicator at bottom: bar showing current vs limit (e.g., "1.2 / 2 pages"). Warning color when > 90% of limit.
- "Save" button that creates a new version via `saveVersion()`.

**`CuratePanel.tsx`** — Right panel, "Curate" tab. Top: ATS score displayed using the SVG circular progress ring pattern from the design library (red stroke < 50, amber 50-75, green > 75). Below: "Missing Keywords" as red pill badges. Then: scrollable list of all bank bullets ranked by relevance score, using the confidence bar pattern from the design library (`h-1.5 rounded-full` bars). Each item shows: checkbox (selected/not), company, truncated bullet text, relevance score. Checked items = AI-selected bullets. User can check/uncheck to swap bullets in/out. On change: update editor store and trigger ATS score recalculation via `useATSScore()`. Condensed/expanded toggle per role.

**`ATSScore.tsx`** — Reusable ATS score display component. Uses the SVG circular progress ring from the design library: `<svg>` with two `<circle>` elements (background track in `text-slate-200`, colored arc via `stroke-dashoffset`). Color thresholds: `text-rose-500` (< 50), `text-amber-500` (50-75), `text-emerald-500` (> 75). Score number centered inside. Used in CuratePanel and Dashboard cards.

**`CheckerResults.tsx`** — Right panel, "Checker" tab. "Run Checker" button at top (gradient CTA, calls `useCheck()`). Loading state: inline info alert ("AI Analysis Running" pattern from design library). Results: list of bullets with:
- Pass/fail badge: pass uses `bg-emerald-50 text-emerald-600 border border-emerald-100`, fail uses `bg-red-50 text-red-600 border border-red-100` (same badge pattern as table status badges)
- LLM reasoning (expandable accordion)
- NLI confidence bar using the design library `h-1.5 rounded-full` bar pattern (green > 0.7, amber 0.5-0.7, red < 0.5)
- Combined flag color (green/yellow/red)
- "Re-check" button per bullet (ghost style)
- "Dismiss" button for flagged bullets

**`HRReport.tsx`** — Right panel, "HR Report" tab. "Run HR Review" button (calls `useReview()`). Report display:
- Overall score as large number with recommendation badge ("Apply as-is" green / "Apply with revisions" yellow / "Significant gaps" red)
- Category breakdown as horizontal bars with scores
- Gap list: table showing JD requirement, resume status, matching bank bullet (if any)
- Recommendations: ordered list with priority badges. Each recommendation has a "Quick Swap" button that updates the editor store.

**`ConsistencyCheck.tsx`** — Optional section (button in the workspace, not a tab). Clearly labeled "Additional cost: ~$0.40-0.60". Shows side-by-side comparison of divergent bullets between two generations.

**`ExportPanel.tsx`** — Right panel, "Export" tab. Two buttons: "Export DOCX" and "Export PDF". Calls `useExport()` with format. Downloads the blob as a file. Shows warning if no template uploaded. Shows warning if checker hasn't been run.

**`QuickAddBulletModal.tsx`** — Modal accessible from the editor. Fields: Company, Job Title, Date Range Start, Date Range End, Bullet Text (with character count), Early Career checkbox. Calls `useCreateBullet()`. After creation, the new bullet appears in the curate panel.

**`SaveToBankButton.tsx`** — Button shown on each bullet in the editor. Creates a new bank entry from the rewritten text. Calls `useCreateBullet()` with the rewritten text as `bullet_text`.

#### 8.5 Bank Management (`frontend/src/components/bank/`)

**`BulletBankPage.tsx`** — Full page for bullet bank management. Top bar: search input, "Import Excel" button, "Add Bullet" button (gradient CTA: `bg-gradient-to-br from-primary to-primary-container text-white shadow-cta`). Filter row: company dropdown, early career toggle. Table of bullets with inline edit capability. Slide-over panel for add/edit form. Pagination.

**`BulletTable.tsx`** — Table component following the design library data table pattern:
- Container: `bg-white rounded-2xl` with `border border-outline-variant/10 shadow-sm`
- Header row: `bg-surface-container-low` with `text-[10px] font-bold text-outline uppercase tracking-wider` labels
- Body rows: `divide-y divide-outline-variant/10`, hover state `hover:bg-primary/5 transition-colors`
- Selected/active row: `bg-blue-50/50`
- Status badges: `px-2 py-0.5 rounded text-[10px] font-bold uppercase border` with color variants (emerald for active, blue for applied, etc.)
- Pagination footer: `bg-surface-container-low border-t border-outline-variant/10` with page buttons (active: `bg-primary text-white`)
- Columns: Company (with initial avatar `w-8 h-8 rounded bg-slate-100`), Role, Date Range, Bullet Text, Early Career badge, Actions (edit/delete icon buttons)
- Supports inline editing: clicking edit expands the row into a form. Uses `useUpdateBullet()` and `useDeleteBullet()`.

**`BulletForm.tsx`** — Form used in both the slide-over (add) and inline edit. Follow the design library form patterns:
- Labels: `text-[10px] font-bold text-outline uppercase tracking-wider`
- Text inputs: `bg-surface-container-low border-none rounded-xl px-4 py-3 text-sm focus:ring-2 focus:ring-primary/40 transition-shadow`
- Bullet Text textarea with character counter: `text-[10px] font-mono text-outline` aligned right (e.g., "245 / 300")
- Validation errors: `text-[10px] text-rose-500 flex items-center gap-1` with error icon
- Tag input for skills: chips in `bg-primary text-white text-[10px] font-bold rounded-lg uppercase` with close button, inside a `bg-surface-container-low rounded-xl border border-outline-variant/20` container
- Fields: Company, Job Title, Date Range Start, Date Range End, Bullet Text, Early Career checkbox

**`ImportModal.tsx`** — Modal for Excel/CSV import. Download template link. File dropzone following the design library pattern:
- Idle state: `border-2 border-dashed border-outline-variant/40 rounded-2xl p-10 bg-surface hover:bg-surface-container-low transition-colors cursor-pointer` with upload icon
- Success state: `p-4 bg-emerald-50 rounded-xl border border-emerald-200` with check icon, filename, file size, and delete button
- Shows import results: success count, error count, per-row errors.

**`SkillsBankPage.tsx`** — Full page for skills bank. Top: "Add Skill" form (skill name input + category dropdown + add button). "Add Category" button. Main: grid of category cards. Each card: category name header with edit/delete icons, skill chips inside with X to remove.

**`SkillCategoryCard.tsx`** — Card component for a single category. Container: `bg-surface-container-lowest rounded-3xl p-8` (tonal layering, no border). Category name in `font-headline font-bold`. Skills as chips using the design library tag pattern: `inline-flex items-center gap-1 px-2.5 py-1 bg-primary text-white text-[10px] font-bold rounded-lg uppercase` with close button. Category header has edit (rename) and delete actions.

#### 8.6 Settings (`frontend/src/components/settings/`)

**`SettingsPage.tsx`** — Page with vertical tab navigation (inside content area). Tabs: Profile, Static Prompt, Few-Shot Examples, Model Config. Renders the active tab's content.

**`ProfileSettings.tsx`** — Same form as `ProfileForm.tsx` in onboarding but pre-populated with current profile data. "Save Changes" button calls `useUpdateProfile()`.

**`StaticPromptEditor.tsx`** — Large monospace textarea (`font-mono bg-surface-container-low border-none rounded-xl`) showing the current `static_prompt` from profile. "Reset to Default" button (ghost style). "Save" button (gradient CTA) calls `useUpdateProfile({ static_prompt })`.

**`FewShotEditor.tsx`** — List of weak→strong pairs. Each pair: two textareas side by side. Delete button per pair. "Add Example" button at bottom. Uses `useFewShotExamples()`, `useCreateFewShot()`, `useUpdateFewShot()`, `useDeleteFewShot()`.

**`ModelConfigEditor.tsx`** — Three cards: Generation, Checker, Reviewer. Each card: provider dropdown (Anthropic Claude / OpenAI GPT-4o), model dropdown (options change based on provider), temperature slider (0.0-1.0 with displayed value). "Save Configuration" button. This requires a backend endpoint for model config — if not available, store in profile or a separate config endpoint.

---

## Phase 6: Integration & Polish

### Step 9: Wire Frontend to Backend

This step assumes all backend routes from Phases 2-4 are implemented. The API client and hooks from Steps 4-5 handle the wiring. Verify each endpoint works:

1. **Profile**: `GET /api/profile`, `POST /api/profile`, `PATCH /api/profile`
2. **Bullet Bank**: `GET /api/bullet-bank`, `POST /api/bullet-bank`, `PATCH /api/bullet-bank/:id`, `DELETE /api/bullet-bank/:id`, `POST /api/bullet-bank/import`, `GET /api/bullet-bank/template`
3. **Skills Bank**: `GET /api/skills-bank`, `POST /api/skills-bank`, `PATCH /api/skills-bank/:id`, `DELETE /api/skills-bank/:id`
4. **Applications**: `GET /api/applications`, `POST /api/applications`, `PATCH /api/applications/:id`, `DELETE /api/applications/:id`
5. **Versions**: `GET /api/applications/:id/versions`, `GET /api/applications/:id/versions/:vid`
6. **Generate**: `POST /api/applications/:id/generate`
7. **Checker**: `POST /api/applications/:id/versions/:vid/check`
8. **HR Review**: `POST /api/applications/:id/versions/:vid/review`
9. **ATS Score**: `GET /api/applications/:id/versions/:vid/ats-score`
10. **Export**: `POST /api/applications/:id/versions/:vid/export`
11. **Few-Shot**: `GET /api/few-shot-examples`, `POST /api/few-shot-examples`, `PATCH /api/few-shot-examples/:id`, `DELETE /api/few-shot-examples/:id`
12. **Template**: `GET /api/resume-template`, `POST /api/resume-template`, `DELETE /api/resume-template`

### Step 10: Loading States & Error Handling

Apply these patterns consistently across all components:

**Loading states:**
- Page-level: centered spinner with brand color
- Button-level: spinner inside button, button disabled during loading
- Table/list: skeleton rows (gray animated placeholders)
- Long-running operations (generate, check, review): progress indicator with phased status text

**Error handling:**
- API errors: caught by Axios interceptor, displayed as toast via `react-hot-toast`
- Form validation: inline error messages below fields, red border on invalid fields
- Empty states: friendly message with action button (e.g., "No bullets yet. Add your first bullet.")
- Network errors: banner at top "Connection lost. Retrying..."

**Edge case handling per PRD §8:**
- Empty JD: disable Generate button, show "Please paste a job description"
- Short JD (< 50 words): yellow warning banner, allow generation
- Long JD (> 5000 words): truncation warning
- Empty bullet bank: disable Generate, show "Add bullets to your bank before generating"
- Empty skills bank: warning in editor that competencies section will be omitted
- No template uploaded: disable Export buttons, show "Upload a DOCX template in Settings"
- LLM unavailable: toast error, manual editing still works
- Malformed LLM response: toast error "Generation produced an unexpected result. Please try again."

### Step 11: Toast Notifications & Inline Alerts

**Toasts** — Use `react-hot-toast` with custom styling matching the design library floating notification pattern:
- Container: `bg-inverse-surface text-white p-4 rounded-xl shadow-xl` with icon and close button
- Success: emerald check icon (`text-emerald-400`)
- Error: red error icon
- Configure via `react-hot-toast` `Toaster` component with custom `toastOptions`

**Inline Alerts** — Use the design library alert pattern for contextual warnings within pages:
- Info: `p-4 bg-blue-50 border-l-4 border-primary rounded-r-xl flex gap-3` with info icon
- Warning: `p-4 bg-amber-50 border-l-4 border-amber-500 rounded-r-xl flex gap-3` with warning icon
- Use for: short JD warning, empty bank warning, missing template warning, NLI unavailable warning

### Step 12: Real-Time ATS Score Updates

In the `CuratePanel`, when the user checks/unchecks bullets:
1. Update the editor store immediately (optimistic)
2. Debounce 300ms, then call `GET /api/applications/:id/versions/:vid/ats-score` with the current selection as query params (or compute client-side if the backend supports it)
3. Update the displayed ATS score and missing keywords
4. Target: < 500ms response time (backend is pure NLP, no LLM)

### Step 13: Keyboard Shortcuts

Add keyboard shortcuts for power users:
- `Cmd/Ctrl + S`: Save current version
- `Cmd/Ctrl + G`: Generate (when in application workspace)
- `Cmd/Ctrl + K`: Open Quick Add Bullet modal
- `Escape`: Close any open modal

### Step 14: Responsive Considerations

The app is designed for desktop use (localhost tool). Minimum supported width: 1280px at 1440px optimal (per design library viewport spec). The application workspace 3-panel layout should:
- Left panel: `minmax(280px, 35%)` — controls and JD input
- Center panel: `1fr` — editor canvas with generous whitespace
- Right panel: `320px` fixed — analysis tabs
- Below 1280px: collapse right panel behind a toggle button; left panel becomes a collapsible drawer

---

## File Checklist

After implementation, the following files should exist:

```
frontend/src/
├── main.tsx                              (updated)
├── App.tsx                               (replaced)
├── index.css                             (updated with custom styles)
├── types/
│   ├── index.ts
│   ├── profile.ts
│   ├── bulletBank.ts
│   ├── skillsBank.ts
│   ├── application.ts
│   ├── checker.ts
│   ├── hrReport.ts
│   ├── fewShot.ts
│   └── resumeTemplate.ts
├── api/
│   ├── index.ts
│   ├── client.ts
│   ├── profile.ts
│   ├── bulletBank.ts
│   ├── skillsBank.ts
│   ├── applications.ts
│   ├── fewShot.ts
│   ├── resumeTemplate.ts
│   └── config.ts
├── hooks/
│   ├── useProfile.ts
│   ├── useBulletBank.ts
│   ├── useSkillsBank.ts
│   ├── useApplications.ts
│   ├── useFewShot.ts
│   └── useResumeTemplate.ts
├── stores/
│   ├── uiStore.ts
│   └── editorStore.ts
├── components/
│   ├── layout/
│   │   ├── AppShell.tsx
│   │   └── Sidebar.tsx
│   ├── onboarding/
│   │   ├── OnboardingWizard.tsx
│   │   ├── ProfileForm.tsx
│   │   ├── ImportStep.tsx
│   │   ├── SkillsStep.tsx
│   │   └── TemplateStep.tsx
│   ├── dashboard/
│   │   ├── Dashboard.tsx
│   │   ├── KanbanBoard.tsx
│   │   ├── ListView.tsx
│   │   ├── ApplicationCard.tsx
│   │   └── NewApplicationModal.tsx
│   ├── application/
│   │   ├── ApplicationWorkspace.tsx
│   │   ├── JDInput.tsx
│   │   ├── VersionHistory.tsx
│   │   ├── Editor.tsx
│   │   ├── CuratePanel.tsx
│   │   ├── ATSScore.tsx
│   │   ├── CheckerResults.tsx
│   │   ├── HRReport.tsx
│   │   ├── ConsistencyCheck.tsx
│   │   ├── ExportPanel.tsx
│   │   ├── QuickAddBulletModal.tsx
│   │   └── SaveToBankButton.tsx
│   ├── bank/
│   │   ├── BulletBankPage.tsx
│   │   ├── BulletTable.tsx
│   │   ├── BulletForm.tsx
│   │   ├── ImportModal.tsx
│   │   ├── SkillsBankPage.tsx
│   │   └── SkillCategoryCard.tsx
│   └── settings/
│       ├── SettingsPage.tsx
│       ├── ProfileSettings.tsx
│       ├── StaticPromptEditor.tsx
│       ├── FewShotEditor.tsx
│       └── ModelConfigEditor.tsx
└── utils/
    ├── formatDate.ts                     (relative time formatting)
    ├── generateId.ts                     (UUID generation for client-created entities)
    └── cn.ts                             (clsx + tailwind-merge utility)
```

Total: ~50 files. Build in the order specified (Steps 1-14). Each step should result in a working state — no step depends on a later step to compile.
