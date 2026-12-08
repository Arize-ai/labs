# Arize Labs

Monorepo for Arize Labs projects, managed as a
[pnpm workspace](https://pnpm.io/workspaces).

| Path | What |
|---|---|
| [`apps/website`](./apps/website) | The Arize Labs site (Astro), deployed to <https://arize-ai.github.io/labs/> |

## Getting started

Requires Node 22.23.4+ (CI uses 24) and pnpm (the version is pinned in
`packageManager`; `corepack enable` picks it up).

```sh
pnpm install   # installs every workspace package
pnpm dev       # website dev server at localhost:4321/labs/
pnpm build     # builds every package
```

Run a command in one package with `pnpm --filter <name> <command>`, e.g.
`pnpm --filter website check`.

## Adding a package

Put apps under `apps/` (covered by `pnpm-workspace.yaml`), give each its own
`package.json` with a unique `name`, and run `pnpm install` at the root. Add
more globs to `pnpm-workspace.yaml` (for example `packages/*`) for shared
libraries.

## Deploying

The website deploys to GitHub Pages from
[`.github/workflows/deploy-website.yml`](./.github/workflows/deploy-website.yml)
on pushes to `main` that touch `apps/website/` (or the workspace's root
files). GitHub Pages serves one site per repo, so another app that needs
hosting should deploy elsewhere or be published under the website's build.

## License

The code in this repository is licensed under the [MIT license](./LICENSE).
The MIT license covers the code only. It does not cover the site's content:
the posts, research findings, bios and images in `apps/website/src/content`
and `apps/website/src/assets`. Licensing for that content is still to be
decided.

- [`LICENSE`](./LICENSE): the MIT license.
- [`TRADEMARKS.md`](./TRADEMARKS.md): the license doesn't grant rights to the
  Arize, Arize AI, Arize Labs or Phoenix names, logos or other marks.
- [`CODE_OF_CONDUCT.md`](./CODE_OF_CONDUCT.md): the Contributor Covenant,
  for anyone taking part in this repository.
- [`SECURITY.md`](./SECURITY.md): the code is provided as is, without
  security support; how to report a vulnerability privately.
