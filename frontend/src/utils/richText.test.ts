import { describe, it, expect } from "vitest";
import {
  sanitizeRichHtml,
  applyMarkdownBoldWhenPlain,
  normalizeUserRichText,
  richTextToPlain,
} from "./richText";

describe("sanitizeRichHtml", () => {
  it("allows strong, b, em, i, br, p, span", () => {
    expect(sanitizeRichHtml("<strong>bold</strong>")).toBe("<strong>bold</strong>");
    expect(sanitizeRichHtml("<b>bold</b>")).toBe("<b>bold</b>");
    expect(sanitizeRichHtml("<em>italic</em>")).toBe("<em>italic</em>");
    expect(sanitizeRichHtml("<i>italic</i>")).toBe("<i>italic</i>");
    expect(sanitizeRichHtml("a<br>b")).toBe("a<br>b");
    expect(sanitizeRichHtml("<p>para</p>")).toBe("<p>para</p>");
    expect(sanitizeRichHtml("<span>inline</span>")).toBe("<span>inline</span>");
  });

  it("strips disallowed tags but keeps content", () => {
    expect(sanitizeRichHtml("<script>alert(1)</script>")).toBe("alert(1)");
    expect(sanitizeRichHtml("<div>content</div>")).toBe("content");
  });

  it("strips attributes from allowed tags", () => {
    expect(sanitizeRichHtml('<strong class="foo" onclick="x()">b</strong>')).toBe("<strong>b</strong>");
  });

  it("returns empty for empty input", () => {
    expect(sanitizeRichHtml("")).toBe("");
    expect(sanitizeRichHtml("   ")).toBe("");
  });

  it("handles nested allowed tags", () => {
    expect(sanitizeRichHtml("<p><strong>bold</strong> text</p>")).toBe(
      "<p><strong>bold</strong> text</p>"
    );
  });
});

describe("applyMarkdownBoldWhenPlain", () => {
  it("converts **text** to <strong>text</strong>", () => {
    expect(applyMarkdownBoldWhenPlain("**bold**")).toBe("<strong>bold</strong>");
  });

  it("handles mixed content", () => {
    expect(applyMarkdownBoldWhenPlain("Hello **world** here")).toBe(
      "Hello <strong>world</strong> here"
    );
  });

  it("returns empty for empty input", () => {
    expect(applyMarkdownBoldWhenPlain("")).toBe("");
    expect(applyMarkdownBoldWhenPlain("   ")).toBe("");
  });
});

describe("normalizeUserRichText", () => {
  it("applies markdown bold then sanitizes", () => {
    expect(normalizeUserRichText("**bold**")).toBe("<strong>bold</strong>");
  });

  it("preserves allowed HTML with markdown", () => {
    const out = normalizeUserRichText("<p>**bold** text</p>");
    expect(out).toContain("<strong>bold</strong>");
  });
});

describe("richTextToPlain", () => {
  it("strips HTML and returns plain text", () => {
    expect(richTextToPlain("<p>Hello <strong>world</strong></p>")).toBe("Hello world");
  });

  it("collapses whitespace", () => {
    expect(richTextToPlain("  a   b  ")).toBe("a b");
  });

  it("returns empty for empty input", () => {
    expect(richTextToPlain("")).toBe("");
    expect(richTextToPlain("   ")).toBe("");
  });
});
