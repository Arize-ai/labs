# Content license

The site's content is licensed under the
[Creative Commons Attribution 4.0 International license](https://creativecommons.org/licenses/by/4.0/)
(CC BY 4.0); the full text is in
[`LICENSE-CC-BY-4.0.txt`](./LICENSE-CC-BY-4.0.txt). The code is licensed
separately, under the [MIT license](../../LICENSE).

## What it covers

- Posts, research findings, pages and bios in [`src/content`](./src/content).
- Images in [`src/assets`](./src/assets), except those listed below.
- The diagrams and charts in posts, as they appear on the site.

Code samples in posts, and the source code of the components that draw
figures, are MIT, like the rest of the code.

## What it doesn't cover

These keep their own terms:

- **Marks.** The Arize, Arize AI, Arize Labs and Phoenix names, logos and
  other marks, and the OpenInference logo: [`src/assets/arize`](./src/assets/arize),
  [`src/assets/brand`](./src/assets/brand), and the Phoenix logo drawn by
  [`src/components/art/phoenix-glyph.ts`](./src/components/art/phoenix-glyph.ts).
  See [`TRADEMARKS.md`](../../TRADEMARKS.md).
- **Team photos** in [`src/assets/team`](./src/assets/team).
- **The home page hero** in [`src/assets/hero`](./src/assets/hero), an
  adaptation of a CC BY-SA 4.0 photo, shared under CC BY-SA 4.0.
- **Other work by others:** the items on the site's Credits page
  ([`src/lib/credits.ts`](./src/lib/credits.ts)), and quotes, screenshots or
  model outputs from third parties.

## How to give credit

Every post ends with a citation, as a reference line and as BibTeX, built by
[`src/lib/citation.ts`](./src/lib/citation.ts). To cite a post, use it.

To reuse content, give that citation, link to the license, and say if you
changed anything. For example:

> King, Mikyo. (Nov 2026). An open frontier. Arize Labs.
> https://arize-ai.github.io/labs/blog/welcome-to-arize-labs. Licensed under
> [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Excerpted.

To cite the project as a whole, use [`CITATION.cff`](../../CITATION.cff).
