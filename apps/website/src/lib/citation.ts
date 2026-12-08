/**
 * How to cite a post: a reference line and a BibTeX entry, built from the
 * post's frontmatter and its authors' team entries. PostLayout shows both at
 * the end of every post.
 */
import { site } from "../site.config";
import type { Member, Post } from "./content";

export interface CitationAuthor {
  /** "Family, Given", as citations list names. */
  inverted: string;
  /** The family name, for the BibTeX key. */
  family: string;
}

/**
 * A member's name for citations. `citeAs` in the team entry wins; otherwise
 * the last word of `name` is taken as the family name, which is right for
 * most names but not, for example, for two family names.
 */
export function citationAuthor(member: Member): CitationAuthor {
  const override = member.data.citeAs;
  if (override) {
    const [family, given] = override.split(",").map((s) => s.trim());
    return { inverted: given ? `${family}, ${given}` : family, family };
  }
  const words = member.data.name.trim().split(/\s+/);
  const family = words.pop() ?? member.data.name;
  return { inverted: words.length ? `${family}, ${words.join(" ")}` : family, family };
}

const month = (date: Date) => date.toLocaleDateString("en-US", { month: "short", timeZone: "UTC" });
const year = (date: Date) => date.getUTCFullYear();

/** "King, Mikyo and Song, Xander"; with three or more, separated by semicolons. */
function joinNames(names: string[]): string {
  if (names.length <= 1) return names.join("");
  if (names.length === 2) return `${names[0]} and ${names[1]}`;
  return `${names.slice(0, -1).join("; ")}; and ${names.at(-1)}`;
}

/** The reference line: "King, Mikyo. (Dec 2026). Title. Arize Labs. https://…" */
export function citationText(post: Post, authors: CitationAuthor[], url: string): string {
  const { title, pubDate } = post.data;
  const names = joinNames(authors.map((a) => a.inverted));
  // Don't double the full stop after a title that ends in punctuation.
  const titleEnd = /[.?!]$/.test(title) ? "" : ".";
  return `${names}. (${month(pubDate)} ${year(pubDate)}). ${title}${titleEnd} ${site.name}. ${url}.`;
}

/** Characters BibTeX treats as markup; escaped so titles come through as written. */
const bibEscape = (s: string) => s.replace(/[\\{}&%$#_]/g, (c) => (c === "\\" ? "\\textbackslash{}" : `\\${c}`));

/** ASCII letters only, for the key: "Dhinakaran" → "dhinakaran". */
const keyPart = (s: string) => s.normalize("NFKD").replace(/[^A-Za-z]/g, "").toLowerCase();

/** The BibTeX entry, keyed like `king2026prompt-caching-ai-agents`. */
export function citationBibtex(post: Post, authors: CitationAuthor[], url: string): string {
  const { title, pubDate } = post.data;
  const key = `${keyPart(authors[0]?.family ?? site.name)}${year(pubDate)}${post.id}`;
  const fields: [string, string][] = [
    ["title", bibEscape(title)],
    ["author", authors.map((a) => bibEscape(a.inverted)).join(" and ")],
    ["journal", bibEscape(site.name)],
    ["year", String(year(pubDate))],
    ["month", month(pubDate)],
    ["url", url],
  ];
  const width = Math.max(...fields.map(([name]) => name.length));
  const body = fields.map(([name, value]) => `  ${name.padEnd(width)} = {${value}}`).join(",\n");
  return `@article{${key},\n${body}\n}`;
}
