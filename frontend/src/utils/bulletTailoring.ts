import type { SelectedBullet } from "@/types";
import { richTextToPlain } from "@/utils/richText";

/** True when tailored text differs from bank source (after trim). */
export function bulletTailoringChanged(
  b: Pick<SelectedBullet, "original_text" | "rewritten_text">
): boolean {
  return (b.original_text || "").trim() !== (b.rewritten_text || "").trim();
}

/**
 * True when HTML/rich text differs but visible wording is the same (e.g. bold/emphasis only).
 * In that case a word-level diff adds no value.
 */
export function bulletTailoringFormattingOnly(
  b: Pick<SelectedBullet, "original_text" | "rewritten_text">
): boolean {
  if (!bulletTailoringChanged(b)) return false;
  return richTextToPlain(b.original_text) === richTextToPlain(b.rewritten_text);
}

export type TailoringStatus = "as_is" | "tailored";

export function getTailoringStatus(
  b: Pick<SelectedBullet, "original_text" | "rewritten_text">
): TailoringStatus {
  return bulletTailoringChanged(b) ? "tailored" : "as_is";
}

export function summarizeTailoringStats(bullets: SelectedBullet[]) {
  let tailored = 0;
  let asIs = 0;
  for (const b of bullets) {
    if (bulletTailoringChanged(b)) tailored++;
    else asIs++;
  }
  return { tailored, asIs, total: bullets.length };
}
