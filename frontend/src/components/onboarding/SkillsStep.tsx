import { useState } from "react";
import { useSkillsBank } from "@/hooks/useSkillsBank";
import { Select } from "@/components/common/Select";
import { useCreateSkill } from "@/hooks/useSkillsBank";
import { generateId } from "@/utils/generateId";

export default function SkillsStep({
  onBack,
  onNext,
}: {
  onBack: () => void;
  onNext: () => void;
}) {
  const { data: skills = [] } = useSkillsBank();
  const createSkill = useCreateSkill();
  const [skillName, setSkillName] = useState("");
  const [category, setCategory] = useState("Other");

  const categories = Array.from(
    new Set(["Other", ...skills.map((s) => s.category)])
  ).sort();

  const addSkill = () => {
    const name = skillName.trim();
    if (!name) return;
    createSkill.mutate({
      skill_id: generateId("s"),
      skill_name: name,
      category: category || "Other",
    });
    setSkillName("");
  };

  const byCategory = skills.reduce<Record<string, typeof skills>>((acc, s) => {
    (acc[s.category] ??= []).push(s);
    return acc;
  }, {});

  return (
    <div className="max-w-2xl space-y-8">
      <h2 className="font-headline text-2xl font-bold text-on-surface">
        Skills
      </h2>

      <div className="p-4 bg-surface-container-low rounded-xl border border-outline-variant/20">
        <p className="text-[10px] font-bold text-outline uppercase tracking-wider mb-1">
          Optional — You can skip
        </p>
        <p className="text-sm text-on-surface-variant">
          Add skills now or later in Skills Bank. Skills help tailor your resume and competencies section.
        </p>
      </div>

      <div className="flex gap-2">
        <input
          type="text"
          value={skillName}
          onChange={(e) => setSkillName(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && (e.preventDefault(), addSkill())}
          placeholder="Add skill..."
          className="flex-1 bg-surface-container-low border-none rounded-xl px-4 py-3 text-sm"
        />
        <Select
          value={category}
          onChange={setCategory}
          options={
            categories.length > 0
              ? categories.map((c) => ({ value: c, label: c }))
              : [{ value: "", label: "Add a category first" }]
          }
        />
        <button
          onClick={addSkill}
          disabled={!skillName.trim() || createSkill.isPending}
          className="px-4 py-2 bg-primary text-white rounded-xl font-medium disabled:opacity-50"
        >
          Add
        </button>
      </div>

      <div className="space-y-4">
        {Object.entries(byCategory).map(([cat, list]) => (
          <div key={cat}>
            <h3 className="text-sm font-semibold text-on-surface-variant mb-2">
              {cat}
            </h3>
            <div className="flex flex-wrap gap-2">
              {list.map((s) => (
                <span
                  key={s.skill_id}
                  className="inline-flex items-center px-2.5 py-1 bg-primary text-white text-xs font-bold rounded-lg"
                >
                  {s.skill_name}
                </span>
              ))}
            </div>
          </div>
        ))}
      </div>

      <div className="flex justify-between pt-4">
        <button
          onClick={onBack}
          className="px-4 py-2 hover:bg-surface-container-highest rounded-xl"
        >
          Back
        </button>
        <button
          onClick={onNext}
          className="px-6 py-2.5 bg-gradient-to-br from-primary to-primary-container text-white rounded-xl font-semibold shadow-cta"
        >
          Next
        </button>
      </div>
    </div>
  );
}
