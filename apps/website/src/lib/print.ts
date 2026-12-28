/**
 * The per-post part of the print stylesheet (src/styles/print.css), which
 * plain CSS can't know: the running head's title, and which sections are
 * back matter. PostLayout puts it in the post's <head>.
 */
import type { MarkdownHeading } from "astro";
import { outlineOf } from "./content";

/** A CSS string literal, safe inside a <style> element. */
export function cssString(value: string): string {
  return `"${value.replace(/[\\"]/g, "\\$&").replace(/\s+/g, " ").replace(/</g, "\\3c ")}"`;
}

/** A heading id as a CSS id selector. Astro's slugs are plain, but escape what isn't. */
const idSelector = (id: string) => `#${id.replace(/[^\w-]/g, (c) => `\\${c.codePointAt(0)!.toString(16)} `)}`;

/** The running head keeps to one line: long titles end in an ellipsis at a word break. */
export function runningTitle(title: string, max = 64): string {
  if (title.length <= max) return title;
  const cut = title.slice(0, max);
  return `${cut.slice(0, cut.lastIndexOf(" ")).replace(/[\s,.:;–—-]+$/, "")}…`;
}

/** A heading that carries its own number: "Step 1: …", "Part II", "2. Method". */
const SELF_NUMBERED = /^(?:(?:step|part|section|chapter|stage|phase)\s+(?:\d+|[ivx]+)\b|\d+(?:\.\d+)*[.):]\s)/i;

/**
 * - The running head: the post's title at the top right of every page but
 *   the first, which has the title block.
 * - Back matter: sections are numbered (1, 1.1) up to the first `##` that
 *   the outline leaves out (an Appendix or References, see `outlineOf`). From
 *   there on nothing is numbered, except that the `###`s of an Appendix are
 *   lettered A, B, C, as in a paper. The list under References is set as a
 *   bibliography, with hanging indents.
 * - A post whose `##`s number themselves ("Step 1: …", "2. Method") keeps
 *   its own numbers, without print's in front of them.
 */
export function printCss({ title, headings }: { title: string; headings: MarkdownHeading[] }): string {
  // print.css leaves it off the first page, where `@page :first` outranks this.
  const rules = [`@page { @top-right { content: ${cssString(runningTitle(title))}; } }`];
  const numbered = new Set(outlineOf(headings));
  if ([...numbered].some((h) => SELF_NUMBERED.test(h.text))) {
    rules.push(`html:root .post > .body :is(h2, h3)::before { content: none; }`);
  }
  const back = headings.filter((h) => h.depth === 2 && !numbered.has(h));
  if (back.length) {
    const first = idSelector(back[0].slug);
    rules.push(
      `.prose ${first}, .prose ${first} ~ h2, .prose ${first} ~ h3 { counter-increment: none; }`,
      `.prose ${first}::before, .prose ${first} ~ h2::before, .prose ${first} ~ h3::before { content: none; }`,
    );
    for (const h of back.filter((h) => /^Appendix\b/.test(h.text))) {
      const appendix = idSelector(h.slug);
      rules.push(
        `.prose ${appendix} { counter-reset: appendix; }`,
        `.prose ${appendix} ~ h3 { counter-increment: appendix; }`,
        `.prose ${appendix} ~ h3::before { content: counter(appendix, upper-alpha); }`,
      );
    }
    for (const h of back.filter((h) => /^References\b/.test(h.text))) {
      rules.push(
        `.prose ${idSelector(h.slug)} + :is(ul, ol) { padding-left: 1.6em; list-style: none; font-size: 9pt; text-align: left; }`,
        `.prose ${idSelector(h.slug)} + :is(ul, ol) > li { text-indent: -1.6em; }`,
      );
    }
  }
  return `@media print {\n${rules.map((r) => `  ${r}`).join("\n")}\n}`;
}
