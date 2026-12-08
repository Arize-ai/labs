# Arize Labs

The source for [Arize Labs](https://arize-ai.github.io/labs/): the website
where we publish posts and research findings, and the projects behind it.

| Path | What |
|---|---|
| [`apps/website`](./apps/website) | The Arize Labs site (Astro), deployed to <https://arize-ai.github.io/labs/> |

## Development

The repository is a [pnpm workspace](https://pnpm.io/workspaces). It needs
Node 22.23.4+ (CI uses 24) and pnpm, whose version is pinned in
`packageManager`; `corepack enable` picks it up.

```sh
pnpm install   # installs every workspace package
pnpm dev       # website dev server at localhost:4321/labs/
pnpm build     # builds every package
```

Run a command in one package with `pnpm --filter <name> <command>`, for
example `pnpm --filter website check`. Each package has its own `AGENTS.md`
with the details for working in it; the website's design rules are in
[`apps/website/DESIGN.md`](./apps/website/DESIGN.md).

### Adding a package

Put apps under `apps/` (covered by `pnpm-workspace.yaml`), give each its own
`package.json` with a unique `name` and a `license`, and run `pnpm install`
at the root. Add more globs to `pnpm-workspace.yaml` (for example
`packages/*`) for shared libraries.

### Deploying

The website deploys to GitHub Pages from
[`.github/workflows/deploy-website.yml`](./.github/workflows/deploy-website.yml)
on pushes to `main` that touch `apps/website/` (or the workspace's root
files). GitHub Pages serves one site per repo, so another app that needs
hosting should deploy elsewhere or be published under the website's build.

## Community

- [`CODE_OF_CONDUCT.md`](./CODE_OF_CONDUCT.md): the Contributor Covenant,
  for anyone taking part in this repository.
- [`SECURITY.md`](./SECURITY.md): the code is provided as is, without
  security support. Report a vulnerability by email, not in a public issue.

## License

| What | License |
|---|---|
| Code, including code samples in posts | [MIT](./LICENSE) |
| The site's posts, research findings, pages, bios, images and figures | [CC BY 4.0](./apps/website/CONTENT_LICENSE.md), which requires attribution |

Team photos, Arize marks and work by others are not covered by CC BY 4.0;
[`CONTENT_LICENSE.md`](./apps/website/CONTENT_LICENSE.md) lists the
exclusions and shows how to give credit.

Neither license grants rights to the Arize, Arize AI, Arize Labs or Phoenix
names, logos or other marks, or to the OpenInference logo. See
[`TRADEMARKS.md`](./TRADEMARKS.md).

To cite this project, use [`CITATION.cff`](./CITATION.cff), or GitHub's "Cite
this repository" button.
