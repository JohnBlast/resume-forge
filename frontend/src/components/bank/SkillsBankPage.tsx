import { useState, useMemo } from "react";
import { Plus } from "lucide-react";
import { useSkillsBank, useCreateSkill, useSkillSuggestions } from "@/hooks/useSkillsBank";
import SkillCategoryCard from "./SkillCategoryCard";
import type { SkillsBankEntry } from "@/types";
import { Select } from "@/components/common/Select";
import { PageLoadingSkeleton } from "@/components/common/Skeleton";

export default function SkillsBankPage() {
  const { data: skills = [], isLoading } = useSkillsBank();
  const { data: suggestions = {} } = useSkillSuggestions();
  const createSkill = useCreateSkill();
  const [expandedSuggestion, setExpandedSuggestion] = useState<string | null>(null);
  const [skillName, setSkillName] = useState("");
  const [category, setCategory] = useState("");
  const [newCategory, setNewCategory] = useState("");

  const categories = useMemo(() => {
    const set = new Set(skills.map((s) => s.category));
    return Array.from(set).sort();
  }, [skills]);

  const byCategory = useMemo(() => {
    const map: Record<string, SkillsBankEntry[]> = {};
    for (const s of skills) {
      if (!map[s.category]) map[s.category] = [];
      map[s.category].push(s);
    }
    return map;
  }, [skills]);

  const handleAddSkill = async (e: React.FormEvent) => {
    e.preventDefault();
    const cat = category || newCategory.trim();
    if (!skillName.trim() || !cat) return;
    await createSkill.mutateAsync({
      skill_name: skillName.trim(),
      category: cat,
    });
    setSkillName("");
    if (!category) setNewCategory("");
  };

  const handleAddCategory = async (e: React.FormEvent) => {
    e.preventDefault();
    const cat = newCategory.trim();
    if (!cat) return;
    setCategory(cat);
    if (!categories.includes(cat)) {
      await createSkill.mutateAsync({
        skill_name: cat,
        category: cat,
      });
      setNewCategory("");
    }
  };

  if (isLoading) {
    return <PageLoadingSkeleton />;
  }

  return (
    <div className="space-y-6">
      <h1 className="font-headline text-2xl font-bold text-on-surface">
        Skills Bank
      </h1>

      {/* Suggested Skills */}
      {Object.keys(suggestions).length > 0 && (
        <div className="bg-surface-container-low rounded-2xl p-4">
          <h2 className="font-headline font-bold text-on-surface mb-3">
            Suggested Skills
          </h2>
          <p className="text-sm text-on-surface-variant mb-4">
            Click + to add a skill to your bank.
          </p>
          <div className="space-y-3">
            {Object.entries(suggestions).map(([category, skillList]) => (
              <div key={category}>
                <button
                  onClick={() =>
                    setExpandedSuggestion((v) =>
                      v === category ? null : category
                    )
                  }
                  className="flex items-center justify-between w-full text-left py-2 font-medium text-on-surface"
                >
                  {category}
                  <span className="text-outline text-sm">
                    {expandedSuggestion === category ? "−" : "+"}
                  </span>
                </button>
                {expandedSuggestion === category && (
                  <div className="flex flex-wrap gap-2 pl-2">
                    {skillList.map((skill) => (
                      <span
                        key={skill}
                        className="inline-flex items-center gap-1 px-3 py-1.5 bg-surface-container-lowest rounded-full text-sm"
                      >
                        {skill}
                        <button
                          onClick={async () => {
                            await createSkill.mutateAsync({
                              skill_name: skill,
                              category,
                            });
                          }}
                          disabled={createSkill.isPending}
                          className="p-0.5 rounded-full hover:bg-primary/20 text-primary"
                        >
                          <Plus className="w-3.5 h-3.5" />
                        </button>
                      </span>
                    ))}
                  </div>
                )}
              </div>
            ))}
          </div>
        </div>
      )}

      <div className="flex flex-wrap gap-4 items-end">
        <form onSubmit={handleAddSkill} className="flex gap-2 items-end">
          <div>
            <label className="block text-[10px] font-bold text-outline uppercase tracking-wider mb-1">
              Skill
            </label>
            <input
              type="text"
              value={skillName}
              onChange={(e) => setSkillName(e.target.value)}
              placeholder="e.g. Python"
              className="bg-surface-container-low border-none rounded-xl px-4 py-2 text-sm w-40"
            />
          </div>
          <div>
            <label className="block text-[10px] font-bold text-outline uppercase tracking-wider mb-1">
              Category
            </label>
            <Select
              value={category}
              onChange={setCategory}
              options={[
                { value: "", label: "New..." },
                ...categories.map((c) => ({ value: c, label: c })),
              ]}
              size="sm"
              className="w-36"
            />
          </div>
          {!category && (
            <div>
              <label className="block text-[10px] font-bold text-outline uppercase tracking-wider mb-1">
                New category name
              </label>
              <input
                type="text"
                value={newCategory}
                onChange={(e) => setNewCategory(e.target.value)}
                placeholder="e.g. Languages"
                className="bg-surface-container-low border-none rounded-xl px-4 py-2 text-sm w-36"
              />
            </div>
          )}
          <button
            type="submit"
            disabled={!skillName.trim() || (!category && !newCategory.trim())}
            className="px-4 py-2 bg-gradient-to-br from-primary to-primary-container text-white rounded-xl font-semibold shadow-cta disabled:opacity-50"
          >
            Add Skill
          </button>
        </form>
        <form onSubmit={handleAddCategory} className="flex gap-2 items-end">
          <input
            type="text"
            value={newCategory}
            onChange={(e) => setNewCategory(e.target.value)}
            placeholder="New category"
            className="bg-surface-container-low border-none rounded-xl px-4 py-2 text-sm w-40"
          />
          <button
            type="submit"
            disabled={!newCategory.trim()}
            className="px-4 py-2 bg-surface-container-low rounded-xl font-medium disabled:opacity-50"
          >
            Add Category
          </button>
        </form>
      </div>

      <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
        {categories.map((cat) => (
          <SkillCategoryCard
            key={cat}
            category={cat}
            skills={byCategory[cat] ?? []}
          />
        ))}
        {categories.length === 0 && (
          <div className="col-span-full text-center py-16 bg-surface-container-low rounded-2xl">
            <p className="text-on-surface-variant">No skills yet. Add a skill above.</p>
          </div>
        )}
      </div>
    </div>
  );
}
