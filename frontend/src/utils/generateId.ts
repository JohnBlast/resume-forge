export function generateId(prefix = ""): string {
  const hex = crypto.randomUUID().replace(/-/g, "").slice(0, 12);
  return prefix ? `${prefix}_${hex}` : hex;
}
