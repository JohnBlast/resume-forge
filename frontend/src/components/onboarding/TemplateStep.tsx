export default function TemplateStep({
  onBack,
  onFinish,
}: {
  onBack: () => void;
  onFinish: () => void;
}) {
  return (
    <div className="max-w-2xl space-y-8">
      <h2 className="font-headline text-2xl font-bold text-on-surface">You&apos;re almost done</h2>
      <div className="p-4 bg-surface-container-low rounded-xl border border-outline-variant/20">
        <p className="text-sm text-on-surface-variant">
          ResumeForge is now a <strong className="text-on-surface">career coach</strong>: you get bullet,
          summary, and skills recommendations for each job — no DOCX template needed. Finish setup and
          add bullets in Settings or Bullet Bank.
        </p>
      </div>
      <div className="flex justify-between pt-4">
        <button
          type="button"
          onClick={onBack}
          className="px-4 py-2 hover:bg-surface-container-highest rounded-xl"
        >
          Back
        </button>
        <button
          type="button"
          onClick={onFinish}
          className="px-6 py-2.5 bg-gradient-to-br from-primary to-primary-container text-white rounded-xl font-semibold shadow-cta"
        >
          Finish
        </button>
      </div>
    </div>
  );
}
