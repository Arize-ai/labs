// @ts-check
import { defineConfig, envField } from "astro/config";
import mdx from "@astrojs/mdx";
import sitemap from "@astrojs/sitemap";
import { satteri } from "@astrojs/markdown-satteri";
import { defineHastPlugin, defineMdastPlugin } from "satteri";
import pierreLight from "@pierre/theme/pierre-light";
import pierreDark from "@pierre/theme/pierre-dark";

import llmsTxt from "./src/integrations/llms-txt.mjs";
import postPdf from "./src/integrations/post-pdf.mjs";

/**
 * Pierre's themes are typed as readonly objects, which Shiki's mutable theme
 * type doesn't accept; the data is a standard TextMate theme, so pass it as one.
 * @param {unknown} theme
 */
const shikiTheme = (theme) => /** @type {NonNullable<import("astro").ShikiConfig["theme"]>} */ (theme);

/**
 * Where the site is served. The deploy workflow passes the GitHub Pages
 * site's origin and base path (from actions/configure-pages), so a change of
 * the Pages custom domain needs no change here. Local builds default to the
 * production site, https://labs.arize.com.
 */
const SITE = process.env.SITE_ORIGIN || "https://labs.arize.com";
const BASE = process.env.SITE_BASE_PATH || "/";

/**
 * Markdown and MDX links are written root-relative (`/blog/a-post`); prefix
 * them with the base path, as src/lib/url.ts does for links in components.
 */
const BASE_PREFIX = BASE.replace(/\/$/, "");
const isRootRelative = (/** @type {string} */ url) => url.startsWith("/") && !url.startsWith("//");
const baseLinks = defineMdastPlugin({
  name: "base-links",
  link(node, ctx) {
    if (isRootRelative(node.url)) ctx.setField(node, "url", BASE_PREFIX + node.url);
  },
  definition(node, ctx) {
    if (isRootRelative(node.url)) ctx.setField(node, "url", BASE_PREFIX + node.url);
  },
  image(node, ctx) {
    if (isRootRelative(node.url)) ctx.setField(node, "url", BASE_PREFIX + node.url);
  },
});

/**
 * Each Markdown table sits in a scroll box (`.table-scroll`, see global.css),
 * so the table itself can keep the column's width and a wide one scrolls
 * rather than pushing the page sideways.
 */
const tableScroll = defineHastPlugin({
  name: "table-scroll",
  element: {
    filter: ["table"],
    visit(node, ctx) {
      ctx.wrapNode(node, { type: "element", tagName: "div", properties: { className: ["table-scroll"] }, children: [] });
    },
  },
});

/**
 * Pages that exist only under `astro dev`, such as the post header review at
 * /dev/post-headers. They are never built or deployed.
 * @type {import("astro").AstroIntegration}
 */
const devTools = {
  name: "dev-tools",
  hooks: {
    "astro:config:setup": ({ command, injectRoute }) => {
      if (command !== "dev") return;
      injectRoute({ pattern: "/dev/post-headers", entrypoint: "./src/dev/post-headers.astro" });
      injectRoute({ pattern: "/dev/post-headers/[header]/[id]", entrypoint: "./src/dev/post-header.astro" });
    },
  },
};

// https://astro.build/config
export default defineConfig({
  // Canonical links and social card URLs (og:image) are absolute, so `site`
  // must be the host that serves this site.
  site: SITE,
  base: BASE,
  // Fully static: GitHub Pages serves the built files and runs no server code.
  // llms.txt, llms-full.txt and a markdown copy of each post and page: see
  // src/integrations/llms-txt.mjs. A PDF of each post: see
  // src/integrations/post-pdf.mjs.
  integrations: [mdx(), sitemap(), llmsTxt(), postPdf(), devTools],
  // Code blocks use the Pierre theme (https://diffs.com/theme). Shiki emits
  // the light colors inline and the dark ones as --shiki-dark variables;
  // global.css switches to them with the site's theme.
  markdown: {
    processor: satteri({ mdastPlugins: [baseLinks], hastPlugins: [tableScroll] }),
    shikiConfig: { themes: { light: shikiTheme(pierreLight), dark: shikiTheme(pierreDark) } },
  },
  redirects: {},
  // SITE_NOINDEX=true marks every page noindex. Pull request previews set it
  // (see .github/workflows/preview-website.yml), since they are served
  // publicly next to the production site.
  env: {
    schema: {
      SITE_NOINDEX: envField.boolean({ context: "server", access: "public", default: false }),
      // SITE_DRAFTS=true builds draft posts too. Pull request previews set it,
      // so a draft can be reviewed before it is published.
      SITE_DRAFTS: envField.boolean({ context: "server", access: "public", default: false }),
    },
  },
});
