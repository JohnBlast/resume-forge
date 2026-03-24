import { useCallback, useEffect, useRef } from "react";
import { normalizeUserRichText } from "@/utils/richText";
import RichTextDisplay from "./RichTextDisplay";

interface Props {
  value: string;
  onChange: (text: string) => void;
  placeholder?: string;
  bulletId: string;
  disabled?: boolean;
}

/**
 * Contenteditable bullet field that preserves <strong>/<em> (and **bold** on load) instead of flattening to plain text.
 */
export default function RichBulletField({
  value,
  onChange,
  placeholder = "Tailored bullet…",
  bulletId,
  disabled = false,
}: Props) {
  const ref = useRef<HTMLDivElement>(null);
  const prevIdRef = useRef(bulletId);

  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const normalized = normalizeUserRichText(value);
    if (prevIdRef.current !== bulletId) {
      el.innerHTML = normalized || "";
      prevIdRef.current = bulletId;
      return;
    }
    if (document.activeElement === el) return;
    const current = normalizeUserRichText(el.innerHTML);
    if (current !== normalized) {
      el.innerHTML = normalized || "";
    }
  }, [value, bulletId]);

  const handleBlur = useCallback(() => {
    const raw = ref.current?.innerHTML ?? "";
    onChange(normalizeUserRichText(raw));
  }, [onChange]);

  if (disabled) {
    return (
      <div className="min-h-[2rem] py-1 px-2 -mx-2 -my-1 rounded border border-transparent text-sm text-on-surface-variant">
        <RichTextDisplay html={value} className="text-sm text-on-surface" />
      </div>
    );
  }

  return (
    <div className="relative">
      <div
        ref={ref}
        contentEditable
        suppressContentEditableWarning
        onBlur={handleBlur}
        data-placeholder={placeholder}
        className={`min-h-[2rem] py-1 px-2 -mx-2 -my-1 rounded border border-transparent text-sm empty:before:content-[attr(data-placeholder)] empty:before:text-outline [&_strong]:font-semibold [&_b]:font-semibold [&_em]:italic [&_i]:italic hover:border-outline-variant/30 focus:border-primary/50 focus:ring-2 focus:ring-primary/20 focus:outline-none focus:bg-surface-container-low/30`}
      />
    </div>
  );
}
