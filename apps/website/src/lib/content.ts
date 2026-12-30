import { getCollection, type CollectionEntry } from "astro:content";
import { SITE_DRAFTS } from "astro:env/server";
import { withBase } from "./url";

export type Post = CollectionEntry<"posts">;
export type Member = CollectionEntry<"team">;
export type Job = CollectionEntry<"jobs">;
export type Term = CollectionEntry<"glossary">;

/** Whether draft posts are built: in `astro dev`, and where SITE_DRAFTS is set (pull request previews). */
const showDrafts = import.meta.env.DEV || SITE_DRAFTS;

/** Published posts, newest first. Drafts are left out of the production site. */
export async function getPosts(filter: (post: Post) => boolean = () => true): Promise<Post[]> {
  const posts = await getCollection("posts", (post) => (showDrafts || !post.data.draft) && filter(post));
  return posts.sort((a, b) => b.data.pubDate.valueOf() - a.data.pubDate.valueOf());
}

export function getPostsByAuthor(memberId: string): Promise<Post[]> {
  return getPosts((post) => post.data.authors.some((author) => author.id === memberId));
}

export async function getTeam(): Promise<Member[]> {
  const team = await getCollection("team");
  return team.sort((a, b) => a.data.order - b.data.order || a.data.name.localeCompare(b.data.name));
}

/** The curated Labs roles that are open, in the order src/careers.config.ts gives. */
export async function getJobs(): Promise<Job[]> {
  const jobs = await getCollection("jobs");
  return jobs.sort((a, b) => a.data.order - b.data.order);
}

/** Glossary terms in alphabetical order. */
export async function getTerms(): Promise<Term[]> {
  const terms = await getCollection("glossary");
  return terms.sort((a, b) => a.data.term.localeCompare(b.data.term, "en", { sensitivity: "base" }));
}

/** The letter a term is listed under; "#" for one that starts with a digit or symbol. */
export const termLetter = (term: Term) => {
  const first = term.data.term.charAt(0).toUpperCase();
  return /[A-Z]/.test(first) ? first : "#";
};

/** The terms an entry lists as related. Fails the build if one doesn't exist. */
export async function getRelatedTerms(term: Term): Promise<Term[]> {
  const terms = await getTerms();
  return term.data.related.map(({ id }) => {
    const related = terms.find((t) => t.id === id);
    if (!related) throw new Error(`Glossary term "${term.id}" lists an unknown related term: "${id}"`);
    return related;
  });
}

/** The posts an entry lists, without drafts where they aren't built. Fails the build if one doesn't exist. */
export async function getTermPosts(term: Term): Promise<Post[]> {
  const [all, visible] = await Promise.all([getCollection("posts"), getPosts()]);
  return term.data.posts.flatMap(({ id }) => {
    if (!all.some((post) => post.id === id)) throw new Error(`Glossary term "${term.id}" lists an unknown post: "${id}"`);
    return visible.filter((post) => post.id === id);
  });
}

export const tagSlug = (tag: string) =>
  tag.toLowerCase().trim().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");

export async function getTags(): Promise<{ name: string; slug: string; count: number }[]> {
  const counts = new Map<string, { name: string; slug: string; count: number }>();
  for (const post of await getPosts()) {
    for (const name of post.data.tags) {
      const slug = tagSlug(name);
      const entry = counts.get(slug) ?? { name, slug, count: 0 };
      entry.count++;
      counts.set(slug, entry);
    }
  }
  return [...counts.values()].sort((a, b) => b.count - a.count || a.name.localeCompare(b.name));
}

/**
 * Reading time at about 230 words a minute, rounded down. Counts only the
 * prose a reader sees: an appendix or reference list at the end of a post,
 * MDX imports, component tags and link URLs are left out.
 */
export const readingMinutes = (post: Post) => {
  const prose = (post.body ?? "")
    .split(/^##\s+(?:Appendix|References)\b/m)[0]
    .replace(/^(?:import|export)\s.*$/gm, "")
    .replace(/<[^>]*>/g, " ")
    .replace(/\]\([^)]*\)/g, "]");
  return Math.max(1, Math.floor(prose.split(/\s+/).filter(Boolean).length / 230));
};

/** The sections a post's outline lists: its `##` headings, without an appendix or reference list. */
export const outlineOf = <H extends { depth: number; text: string }>(headings: H[]) =>
  headings.filter((h) => h.depth === 2 && !/^(?:Appendix|References)\b/.test(h.text));

/** The seed a post's generated art is drawn with. */
export const postArtSeed = (post: Post) => post.data.artSeed ?? post.id;

export const postUrl = (post: Post) => withBase(`/blog/${post.id}`);
/**
 * A post's PDF: its page printed with the print stylesheet (src/styles/print.css)
 * by src/integrations/post-pdf.mjs, at the post's URL plus `.pdf`.
 */
export const postPdfUrl = (post: Post) => withBase(`/blog/${post.id}.pdf`);
/** Every post has a PDF but a video post, whose page is mostly its video. */
export const postHasPdf = (post: Post) => !post.data.video;
/** The name a downloaded PDF is saved as. */
export const postPdfFilename = (post: Post) => `arize-labs-${post.id}.pdf`;
export const memberUrl = (member: Member | { id: string }) => withBase(`/team/${member.id}`);
export const tagUrl = (tag: string) => withBase(`/blog/tags/${tagSlug(tag)}`);
export const termUrl = (term: Term) => withBase(`/glossary/${term.id}`);
/** Every glossary entry has a PDF, printed like a post's (src/integrations/post-pdf.mjs). */
export const termPdfUrl = (term: Term) => withBase(`/glossary/${term.id}.pdf`);
export const termPdfFilename = (term: Term) => `arize-labs-glossary-${term.id}.pdf`;
