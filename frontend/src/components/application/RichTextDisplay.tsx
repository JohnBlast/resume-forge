import { normalizeUserRichText } from "@/utils/richText";

interface Props {
  html: string | null | undefined;
  className?: string;
}

/** Renders sanitized inline HTML (e.g. <strong> from generation or **bold** in stored text). */
export default function RichTextDisplay({ html, className = "" }: Props) {
  const safe = normalizeUserRichText(html ?? "");
  if (!safe) return null;
  return (
    <span
      className={`[&_strong]:font-semibold [&_b]:font-semibold [&_em]:italic [&_i]:italic ${className}`}
      dangerouslySetInnerHTML={{ __html: safe }}
    />
  );
}
