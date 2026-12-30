import { defineCollection, reference } from "astro:content";
import { glob } from "astro/loaders";
import { z } from "astro/zod";
import { ART_NAMES } from "./components/art/cover-art";
import { careers } from "./careers.config";
import { greenhouseLoader, jobSchema } from "./lib/greenhouse";

const GLOSSARY_CATEGORIES = ["Agents", "Annotation", "Evaluation", "Inference", "Observability"] as const;

const team = defineCollection({
  loader: glob({ pattern: "**/*.{md,yaml}", base: "./src/content/team" }),
  schema: ({ image }) =>
    z.object({
      name: z.string(),
      /** The name as citations list it, "Family, Given", when the last word of `name` isn't the family name. */
      citeAs: z.string().optional(),
      role: z.string(),
      avatar: image().optional(),
      links: z
        .object({
          github: z.url(),
          x: z.url(),
          linkedin: z.url(),
          website: z.url(),
        })
        .partial()
        .default({}),
      order: z.number().default(100),
    }),
});

const posts = defineCollection({
  loader: glob({ pattern: "**/*.{md,mdx}", base: "./src/content/posts" }),
  schema: ({ image }) =>
    z.object({
      title: z.string(),
      description: z.string(),
      /**
       * The abstract at the top of the post's PDF and printed copy, for a
       * post written as a paper. Defaults to `description`.
       */
      abstract: z.string().optional(),
      pubDate: z.coerce.date(),
      updatedDate: z.coerce.date().optional(),
      authors: z.array(reference("team")).min(1),
      tags: z.array(z.string()).default([]),
      cover: image().optional(),
      /**
       * A video post: the video replaces the cover at the top of the post and
       * is announced to social platforms (og:video) and search (VideoObject).
       * Set `src` for a self-hosted MP4 or `youtube` for a YouTube id.
       */
      video: z
        .object({
          /** An MP4 file, root-relative (under public/) or an absolute https URL. */
          src: z.string().optional(),
          /** A YouTube video id, instead of `src`. */
          youtube: z.string().regex(/^[\w-]{11}$/, "a YouTube id is 11 characters").optional(),
          /** The frame shown before playback, and on the post's social card. */
          poster: image(),
          /** Length in seconds. */
          duration: z.number().int().positive(),
          width: z.number().int().positive().default(1920),
          height: z.number().int().positive().default(1080),
          /** WebVTT captions, root-relative (under public/). */
          captions: z.string().optional(),
        })
        .refine((v) => !!v.src !== !!v.youtube, "set exactly one of `video.src` and `video.youtube`")
        .optional(),
      /** A hand-made 1200 × 630 social image, instead of the generated card. */
      ogImage: image().optional(),
      /**
       * The generated cover art when there's no `cover` image: a style from
       * cover-art.ts or a drawing in components/art/drawings. Picked from the
       * post id if omitted.
       */
      art: z
        .string()
        .refine((name) => ART_NAMES.includes(name), { message: `\`art\` must be one of: ${ART_NAMES.join(", ")}` })
        .optional(),
      /** The seed the art is drawn with, instead of the post id: the one picked in the graphics studio. */
      artSeed: z.string().optional(),
      /**
       * How a post with generated art opens (a `cover` image or a video
       * always sits under a plain title block):
       * - `beside`: the art printed large beside the title, like the social card.
       * - `below`: a plain title block, with the art as the first thing under it.
       * - `text`: a plain title block and no art; the social card keeps it.
       */
      header: z.enum(["beside", "below", "text"]).default("beside"),
      /**
       * Opens the post with an outline: its sections as a list of links under
       * the title block. With `header: below`, the art sits beside the list
       * instead of above it.
       */
      outline: z.boolean().default(false),
      draft: z.boolean().default(false),
    }),
});

/** Standalone pages whose copy lives in Markdown (mission, about, ...). */
const pages = defineCollection({
  loader: glob({ pattern: "**/*.{md,mdx}", base: "./src/content/pages" }),
  schema: z.object({
    title: z.string(),
    description: z.string(),
  }),
});

/** The curated Labs roles (src/careers.config.ts), as Greenhouse lists them at build time. */
const jobs = defineCollection({
  loader: greenhouseLoader({ board: careers.board, roles: careers.roles }),
  schema: jobSchema,
});

/** A work an entry cites or recommends. Leave out `year` for documentation that is kept up to date. */
const work = z.object({
  /** As the reference lists them: "Guo, C., Pleiss, G., et al." */
  authors: z.string(),
  year: z.number().int().optional(),
  title: z.string(),
  /** Where it was published: a conference, a journal, a blog. */
  venue: z.string(),
  url: z.url(),
});

/** Glossary terms, one file each. The filename is the term's URL: /glossary/<filename>. */
const glossary = defineCollection({
  loader: glob({ pattern: "**/*.{md,mdx}", base: "./src/content/glossary" }),
  schema: z.object({
    term: z.string(),
    /** One plain sentence: the entry on the index, and the standfirst on the term's page. */
    definition: z.string(),
    /** Other names for the same thing. */
    aliases: z.array(z.string()).default([]),
    category: z.enum(GLOSSARY_CATEGORIES),
    /** When the entry was last checked against its sources. */
    updatedDate: z.coerce.date(),
    /** The drawing on the term's social card, by name, as for a post. Picked from the filename if omitted. */
    art: z
      .string()
      .refine((name) => ART_NAMES.includes(name), { message: `\`art\` must be one of: ${ART_NAMES.join(", ")}` })
      .optional(),
    related: z.array(reference("glossary")).default([]),
    posts: z.array(reference("posts")).default([]),
    /** Works the entry cites. Link each one where the text relies on it. */
    sources: z.array(work).min(1),
    /** Further reading the entry doesn't cite, with a line on what each work adds. */
    research: z.array(work.extend({ note: z.string() })).default([]),
  }),
});

export const collections = { team, posts, pages, jobs, glossary };
