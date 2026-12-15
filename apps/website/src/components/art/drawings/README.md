# Cover-art drawings

A drawing is cover art made for one post, in the same halftone language as
the styles in [`cover-art.ts`](../cover-art.ts). Each file here is one
drawing; its file name is the name a post uses:

```yaml
art: telescope-field     # drawings/telescope-field.js
artSeed: "telescope:3#2" # optional: the seed it was chosen at
```

Without `artSeed` the post id is the seed, so the details of the drawing
vary with it but the subject doesn't.

Drawings are made in the graphics studio (`rickarize/labs-graphics`), which
runs the same engine, and exported from there as a ready file. A file has
the shape:

```js
// A one-line description of what the drawing shows.
export const about = { prompt: "…", seed: "…", engine: "…" };

export default function draw(g, rand, seed, k) {
  // g.print(light) once, then rules with g.line, g.fadeLine and g.box.
}
```

`k` holds the drawing box and helpers (see `KIT` in `cover-art.ts`). A
drawing must be deterministic: no `Math.random`, no imports, no I/O.
