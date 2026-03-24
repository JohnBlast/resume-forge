import { diffWordsWithSpace } from "diff";
import { richTextToPlain } from "@/utils/richText";

interface Props {
  originalText: string;
  revisedText: string;
  className?: string;
}

/**
 * Tracked-changes style inline diff: removals (strikethrough + rose), additions (green highlight).
 */
export default function BulletTextDiff({ originalText, revisedText, className = "" }: Props) {
  const parts = diffWordsWithSpace(
    richTextToPlain(originalText || ""),
    richTextToPlain(revisedText || "")
  );

  return (
    <p
      className={`text-sm whitespace-pre-wrap leading-relaxed text-on-surface ${className}`}
      aria-label="Tracked changes: bank text compared to tailored text"
    >
      {parts.map((part, i) => {
        if (part.added) {
          return (
            <mark
              key={i}
              className="bg-emerald-200/90 text-emerald-950 px-0.5 rounded-sm font-normal"
            >
              {part.value}
            </mark>
          );
        }
        if (part.removed) {
          return (
            <span
              key={i}
              className="line-through decoration-rose-700/80 text-rose-900 bg-rose-100/80 px-0.5 rounded-sm"
            >
              {part.value}
            </span>
          );
        }
        return <span key={i}>{part.value}</span>;
      })}
    </p>
  );
}
