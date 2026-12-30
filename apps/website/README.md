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

The [deployment workflow](../../.github/workflows/deploy-website.yml) builds
the site when a push to `main` changes the website or workspace files. It
pushes the build to the `gh-pages` branch, which GitHub Pages serves. It
deploys only from `main`, including when run by hand.

To set this up, or after moving from a GitHub Actions Pages source:

1. Run the deployment workflow on `main` (**Actions** > **Deploy website to
   GitHub Pages** > **Run workflow**). This creates `gh-pages` with the site,
   its `CNAME` and `.nojekyll` at the root.
2. In **Settings** > **Pages**, set **Source** to **Deploy from a branch**,
   with branch `gh-pages` and folder `/ (root)`.

Until the source is `gh-pages`, Pages keeps serving the last site it got from
GitHub Actions, and previews time out waiting for Pages and post no comment.

GitHub Pages serves the site at <https://labs.arize.com>, the custom domain in
the repository's Pages settings. The workflow reads the origin and base path
from those settings and writes the domain to a `CNAME` file on the branch, so
the site also builds correctly under a base path such as `/labs`. To keep that
true, pass root-relative internal links in Astro and JSX through `withBase`
from `src/lib/url.ts`. Links and images in Markdown and MDX get the base path
automatically.

### Preview a pull request

The [preview workflow](../../.github/workflows/preview-website.yml) builds the
site for each pull request that changes the website or workspace files. It
serves the build at `https://labs.arize.com/pr-preview/pr-NUMBER/`. Once Pages
serves the preview, the workflow comments its link on the pull request. Each
new push rebuilds the preview and updates that comment. The workflow run's
summary links the preview too.

- Previews live in the `pr-preview/` folder of the `gh-pages` branch. The
  production deploy leaves that folder alone.
- Closing the pull request deletes its preview.
- A preview includes posts marked `draft: true` (`SITE_DRAFTS=true`), which
  the production site leaves out. Anyone with the preview's URL can read them.
- Every page in a preview is marked `noindex` (`SITE_NOINDEX=true`), so search
  engines don't list it.
- Pull requests from forks get no preview, because GitHub gives their
  workflows a read-only token.

If a pull request has no preview comment, open the **Preview website** run on
its **Checks** tab. A failed build or deploy posts no comment.

## Add content

- To add a team member, create `src/content/team/HANDLE.md`. Set `name` and
  `role`, then write the bio in the body.
- To add a post, create `src/content/posts/SLUG.md` or use `.mdx` for components.
  Set `title`, `description`, `pubDate`, and `authors`. Each author ID must
  match a team member's filename without the extension. A post written as a
  paper can also set `abstract`, the abstract its PDF opens with.

- To add a glossary term, create `src/content/glossary/TERM.md` (or `.mdx`
  for figures). The filename is its URL, `/glossary/TERM`. Set `term`, `definition`, `category`,
  `updatedDate` and `sources`, then write the explanation in the body. Link
  each source where the text relies on it, and put further reading in
  `research` with a `note`. `related` and `posts` take filenames without the
  extension; the build fails if one doesn't exist.

Every post but a video post gets a PDF at `/blog/SLUG.pdf`, printed by
Google Chrome at the end of `build` (see "Print and PDF" in the design
guide). Without Chrome, run `pnpm exec playwright-core install chromium`, or
set `PDF_BROWSER` to a Chrome or Chromium binary. Set `SITE_PDF=false` to
build without PDFs. Under `dev`, `/blog/SLUG.pdf` prints the post on request.
Glossary terms get one too, at `/glossary/TERM.pdf`.

A post without a `cover` image gets generated cover art. Set `art` to pick
a style or a drawing from [`src/components/art/drawings`](src/components/art/drawings/README.md),
`artSeed` to pin the seed it was chosen at, and `header` to `beside`,
`below` or `text` to choose how the post opens (see the design guide).
Under `astro dev`, `/dev/post-headers` shows every post with each header.

See [the content schemas](src/content.config.ts) for optional fields and the
[design guide](DESIGN.md) for page layouts and style tokens.
