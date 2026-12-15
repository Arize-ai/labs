# Arize Labs website

## Run locally

Install Node.js 22.23.4 or later. From the repository root, run these commands.

```sh
corepack enable
pnpm install
pnpm dev
```

Open [the local website](http://localhost:4321/labs/). For other commands, run
`pnpm --filter website COMMAND` from the root or `pnpm COMMAND` from
`apps/website/`.

| Command | Action |
| --- | --- |
| `check` | Type-check Astro and TypeScript files. |
| `build` | Type-check and build to `dist/`. |
| `preview` | Serve the build locally. |

## Preview a post in VS Code

1. Open the repository folder in VS Code and install the recommended
   extensions when prompted (Astro and MDX).
2. Open the post, such as `src/content/posts/SLUG.mdx`.
3. In **Run and Debug**, start **Website: preview the open post**. It runs the
   development server and opens `/labs/blog/SLUG/` in your browser.
4. Edit and save. The page reloads with each save, figures included.

To keep the preview inside VS Code, run **Simple Browser: Show** from the
Command Palette and paste the same URL.

## Deploy

The [deployment workflow](../../.github/workflows/deploy-website.yml) publishes
the site to GitHub Pages when a push to `main` changes the website or workspace
files.

The site uses the `/labs` base path on GitHub Pages. In Astro and JSX, pass
root-relative internal links through `withBase` from `src/lib/url.ts`. Markdown
links and images in Markdown and MDX get the base path automatically.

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
