import { useState, useEffect } from "react";
import { useFewShotExamples, useCreateFewShot, useUpdateFewShot, useDeleteFewShot } from "@/hooks/useFewShot";
import type { FewShotExample } from "@/types";
import { PageLoadingSkeleton } from "@/components/common/Skeleton";

function FewShotRow({
  example,
  onUpdate,
  onDelete,
}: {
  example: FewShotExample;
  onUpdate: (id: string, data: { weak_bullet?: string; strong_bullet?: string }) => void;
  onDelete: (id: string) => void;
}) {
  const [weak, setWeak] = useState(example.weak_bullet);
  const [strong, setStrong] = useState(example.strong_bullet);

  useEffect(() => {
    setWeak(example.weak_bullet);
    setStrong(example.strong_bullet);
  }, [example.weak_bullet, example.strong_bullet]);

  return (
    <div className="bg-surface-container-low rounded-xl p-4 flex gap-4">
      <div className="flex-1 space-y-2">
        <label className="block text-[10px] font-bold text-outline uppercase">Weak</label>
        <textarea
          value={weak}
          onChange={(e) => setWeak(e.target.value)}
          onBlur={() => onUpdate(example.example_id, { weak_bullet: weak })}
          rows={2}
          className="w-full bg-surface-container-lowest rounded-lg px-3 py-2 text-sm"
        />
        <label className="block text-[10px] font-bold text-outline uppercase">Strong</label>
        <textarea
          value={strong}
          onChange={(e) => setStrong(e.target.value)}
          onBlur={() => onUpdate(example.example_id, { strong_bullet: strong })}
          rows={2}
          className="w-full bg-surface-container-lowest rounded-lg px-3 py-2 text-sm"
        />
      </div>
      <button
        onClick={() => onDelete(example.example_id)}
        className="self-start px-3 py-1 text-error hover:bg-error-container rounded"
      >
        Delete
      </button>
    </div>
  );
}

export default function FewShotEditor() {
  const { data: examples = [], isLoading } = useFewShotExamples();
  const createFewShot = useCreateFewShot();
  const updateFewShot = useUpdateFewShot();
  const deleteFewShot = useDeleteFewShot();

  const handleAdd = async () => {
    await createFewShot.mutateAsync({
      weak_bullet: "Weak example...",
      strong_bullet: "Strong rewrite...",
    });
  };

  if (isLoading) {
    return <PageLoadingSkeleton />;
  }

  return (
    <div className="space-y-6 max-w-3xl">
      <h2 className="font-headline text-xl font-bold">Few-Shot Examples</h2>
      <p className="text-sm text-on-surface-variant">
        Weak → strong bullet pairs used to guide AI rewriting.
      </p>
      <div className="space-y-4">
        {examples.map((ex) => (
          <FewShotRow
            key={ex.example_id}
            example={ex}
            onUpdate={(id, data) => updateFewShot.mutate({ id, data })}
            onDelete={(id) => deleteFewShot.mutate(id)}
          />
        ))}
      </div>
      <button
        onClick={handleAdd}
        className="px-6 py-2.5 bg-surface-container-low rounded-xl font-medium hover:bg-surface-container"
      >
        Add Example
      </button>
    </div>
  );
}
