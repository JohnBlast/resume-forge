/**
 * Inline rich text for resume bullets/summary: safe subset of HTML plus **markdown-style** bold.
 */

const ALLOWED_TAGS = new Set(["STRONG", "B", "EM", "I", "BR", "P", "SPAN"]);

function escapeHtml(t: string): string {
  return t
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function sanitizeNode(node: Node) {
  for (const child of [...node.childNodes]) {
    if (child.nodeType === Node.TEXT_NODE) continue;
    if (child.nodeType === Node.COMMENT_NODE) {
      child.remove();
      continue;
    }
    if (child.nodeType !== Node.ELEMENT_NODE) {
      child.remove();
      continue;
    }
    const el = child as HTMLElement;
    if (!ALLOWED_TAGS.has(el.tagName)) {
      while (el.firstChild) node.insertBefore(el.firstChild, el);
      node.removeChild(el);
      continue;
    }
    for (const a of [...el.attributes]) el.removeAttribute(a.name);
    if (el.tagName !== "BR") sanitizeNode(el);
  }
}

/**
 * Parse string as HTML fragment, allow only inline-ish tags, strip attributes and scripts.
 */
export function sanitizeRichHtml(html: string): string {
  const raw = (html ?? "").trim();
  if (!raw) return "";
  const doc = new DOMParser().parseFromString(`<div id="rf-root">${raw}</div>`, "text/html");
  const root = doc.getElementById("rf-root");
  if (!root) return escapeHtml(raw);
  sanitizeNode(root);
  return root.innerHTML;
}

/**
 * Apply **bold** → <strong> even when the string also contains HTML (e.g. mixed LLM output).
 */
export function applyMarkdownBoldWhenPlain(input: string): string {
  const s = input ?? "";
  if (!s.trim()) return "";
  return s.replace(/\*\*([^*]+)\*\*/g, (_, inner: string) => `<strong>${escapeHtml(inner)}</strong>`);
}

/** Normalize for storage/display: markdown bold + sanitize HTML. */
export function normalizeUserRichText(input: string | null | undefined): string {
  const merged = applyMarkdownBoldWhenPlain(input ?? "");
  return sanitizeRichHtml(merged);
}

/** Plain text for diff, ATS-style copy, etc. */
export function richTextToPlain(html: string | null | undefined): string {
  const raw = html ?? "";
  if (!raw.trim()) return "";
  if (typeof document === "undefined") return raw.replace(/<[^>]+>/g, " ").replace(/\s+/g, " ").trim();
  const d = document.createElement("div");
  d.innerHTML = sanitizeRichHtml(applyMarkdownBoldWhenPlain(raw));
  return (d.textContent || "").replace(/\s+/g, " ").trim();
}
