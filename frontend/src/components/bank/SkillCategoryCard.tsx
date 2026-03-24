import { Pencil, Trash2, X } from "lucide-react";
import { useState } from "react";
import { useUpdateSkill, useDeleteSkill } from "@/hooks/useSkillsBank";
import type { SkillsBankEntry } from "@/types";

interface Props {
  category: string;
  skills: SkillsBankEntry[];
}

export default function SkillCategoryCard({ category, skills }: Props) {
  const [editingCategory, setEditingCategory] = useState(false);
  const [categoryName, setCategoryName] = useState(category);
  const updateSkill = useUpdateSkill();
  const deleteSkill = useDeleteSkill();

  const handleRenameCategory = async () => {
    if (categoryName.trim() && categoryName !== category) {
      for (const s of skills) {
        await updateSkill.mutateAsync({
          id: s.skill_id,
          data: { category: categoryName.trim() },
        });
      }
      setEditingCategory(false);
    } else {
      setEditingCategory(false);
      setCategoryName(category);
    }
  };

  const handleDeleteCategory = () => {
    for (const s of skills) {
      deleteSkill.mutate(s.skill_id);
    }
  };

  return (
    <div className="bg-surface-container-lowest rounded-3xl p-8 shadow-tonal">
      <div className="flex items-center justify-between mb-4">
        {editingCategory ? (
          <div className="flex-1 flex gap-2">
            <input
              type="text"
              value={categoryName}
              onChange={(e) => setCategoryName(e.target.value)}
              className="bg-surface-container-low rounded-xl px-3 py-1 text-sm flex-1"
              autoFocus
              onBlur={handleRenameCategory}
              onKeyDown={(e) => e.key === "Enter" && handleRenameCategory()}
            />
          </div>
        ) : (
          <h3 className="font-headline font-bold text-on-surface">{category}</h3>
        )}
        {!editingCategory && (
          <div className="flex gap-1">
            <button
              onClick={() => setEditingCategory(true)}
              className="p-2 hover:bg-surface-container-low rounded"
              aria-label="Rename category"
            >
              <Pencil className="w-4 h-4" />
            </button>
            <button
              onClick={handleDeleteCategory}
              className="p-2 hover:bg-error-container rounded text-error"
              aria-label="Delete category"
            >
              <Trash2 className="w-4 h-4" />
            </button>
          </div>
        )}
      </div>
      <div className="flex flex-wrap gap-2">
        {skills.map((s) => (
          <span
            key={s.skill_id}
            className="inline-flex items-center gap-1 px-2.5 py-1 bg-primary text-white text-[10px] font-bold rounded-lg uppercase"
          >
            {s.skill_name}
            <button
              onClick={() => deleteSkill.mutate(s.skill_id)}
              className="hover:bg-white/20 rounded p-0.5"
            >
              <X className="w-3 h-3" />
            </button>
          </span>
        ))}
      </div>
    </div>
  );
}
