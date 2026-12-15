# Arize Labs website

## Run locally

Install Node.js 22.23.4 or later. From the repository root, run these commands.

```sh
corepack enable
pnpm install
pnpm dev
```

Open [the local website](http://localhost:4321/). For other commands, run
`pnpm --filter website COMMAND` from the root or `pnpm COMMAND` from
`apps/website/`.

| Command | Action |
| --- | --- |
| `check` | Type-check Astro and TypeScript files. |
| `build` | Type-check and build to `dist/`. |
| `preview` | Serve the build locally. |

## Deploy

The [deployment workflow](../../.github/workflows/deploy-website.yml) publishes
the site to GitHub Pages when a push to `main` changes the website or workspace
files.

GitHub Pages serves the site at <https://labs.arize.com>, the custom domain in
the repository's Pages settings. The workflow reads the origin and base path
from those settings, so the site also builds correctly under a base path such
as `/labs`. To keep that true, pass root-relative internal links in Astro and
JSX through `withBase` from `src/lib/url.ts`. Links and images in Markdown and
MDX get the base path automatically.

## Add content

- To add a team member, create `src/content/team/HANDLE.md`. Set `name` and
  `role`, then write the bio in the body.
- To add a post, create `src/content/posts/SLUG.md` or use `.mdx` for components.
  Set `title`, `description`, `pubDate`, and `authors`. Each author ID must
  match a team member's filename without the extension.

A post without a `cover` image gets generated cover art. Set `art` to pick
a style or a drawing from [`src/components/art/drawings`](src/components/art/drawings/README.md),
`artSeed` to pin the seed it was chosen at, and `header` to `beside`,
`below` or `text` to choose how the post opens (see the design guide).
Under `astro dev`, `/dev/post-headers` shows every post with each header.

See [the content schemas](src/content.config.ts) for optional fields and the
[design guide](DESIGN.md) for page layouts and style tokens.
