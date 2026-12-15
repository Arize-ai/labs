/**
 * Asset packs: the brand artwork as ZIP files, one per brand colour and one
 * with every colour, for merch and print. Drawn at build time from the SVGs
 * by /brand/packs/[file].ts, so they can't drift from the artwork.
 *
 * Each colour holds the lockup, mark and wordmark as an SVG and as a
 * transparent PNG big enough to fill a full-front print (12 × 16 in) at
 * 300 dpi, so print-on-demand editors such as Fourthwall don't flag it as
 * low quality at any placement.
 */
import { art, colors, type ArtworkName } from "./brand";
import { artworkSvg, renderArtwork } from "./brand-raster";
import { withBase } from "./url";
import { zip, type ZipEntry } from "./zip";

/** Print resolution, in dots per inch. */
export const PRINT_DPI = 300;
/** Pixels along each PNG's longer edge: 16 in at 300 dpi. */
export const PRINT_LONG_EDGE = 4800;

export type PackColor = keyof typeof colors;

export interface PackTone {
  id: PackColor;
  label: string;
  hex: string;
  /** Which grounds this colour is for. */
  use: string;
}

/** In the order the guidelines list them. */
export const packTones: PackTone[] = [
  { id: "ink", label: "Ink", hex: colors.ink, use: "light grounds and garments" },
  { id: "paper", label: "Paper", hex: colors.paper, use: "dark grounds and garments" },
  { id: "white", label: "White", hex: colors.white, use: "dark garments, where paper reads too warm" },
  { id: "black", label: "Black", hex: colors.black, use: "light garments, where a process needs pure black" },
];

export interface Pack {
  /** File name, and the last segment of its URL under /brand/packs/. */
  file: string;
  label: string;
  tones: PackTone[];
}

/** Where each pack is served. */
export const packUrl = (pack: Pack) => withBase(`/brand/packs/${pack.file}`);

export const packs: Pack[] = [
  ...packTones.map((tone) => ({ file: `arize-labs-${tone.id}.zip`, label: tone.label, tones: [tone] })),
  { file: "arize-labs-all-colours.zip", label: "All colours", tones: packTones },
];

const artworks = Object.keys(art) as ArtworkName[];

/** Renders are shared between a colour's own pack and the all-colours pack. */
const rendered = new Map<string, Promise<Buffer>>();
function png(name: ArtworkName, tone: PackTone): Promise<Buffer> {
  const key = `${name}-${tone.id}`;
  if (!rendered.has(key)) rendered.set(key, renderArtwork(name, tone.hex, PRINT_LONG_EDGE, PRINT_DPI));
  return rendered.get(key)!;
}

function inches(px: number): string {
  return (px / PRINT_DPI).toFixed(1).replace(/\.0$/, "");
}

function readme(pack: Pack): string {
  const sizes = artworks.map((name) => {
    const { w, h } = art[name].viewBox;
    const scale = PRINT_LONG_EDGE / Math.max(w, h);
    const [pw, ph] = [Math.round(w * scale), Math.round(h * scale)];
    return `  ${name.padEnd(9)} ${pw} × ${ph} px  (${inches(pw)} × ${inches(ph)} in at ${PRINT_DPI} dpi)`;
  });
  const tones = pack.tones.map((t) => `  ${t.label.padEnd(6)} ${t.hex}  for ${t.use}`);
  return [
    `Arize Labs asset pack: ${pack.label.toLowerCase()}`,
    "",
    "Each colour folder holds the lockup, mark and wordmark as:",
    "  .svg        single-colour outlines; scale to any size",
    `  -print.png  transparent, ${PRINT_DPI} dpi, ${PRINT_LONG_EDGE} px on the long edge`,
    "",
    "Colours:",
    ...tones,
    "",
    "PNG sizes:",
    ...sizes,
    "",
    "Upload the PNG to print-on-demand editors. It fills a 12 × 16 in",
    "full-front print area at 300 dpi; smaller placements print sharper still.",
    "Keep one bore diameter of clear space around the artwork, and don't",
    "stretch, rotate or recolour it.",
    "",
    `Brand guidelines: ${new URL(withBase("/brand"), import.meta.env.SITE)}`,
    "",
  ].join("\n");
}

export async function renderPack(pack: Pack): Promise<Buffer> {
  const root = pack.file.replace(/\.zip$/, "");
  const entries: ZipEntry[] = [{ name: `${root}/README.txt`, data: Buffer.from(readme(pack)) }];
  for (const tone of pack.tones) {
    for (const name of artworks) {
      const base = `${root}/${tone.id}/arize-labs-${name}-${tone.id}`;
      entries.push({ name: `${base}.svg`, data: Buffer.from(artworkSvg(name, tone.hex)) });
      entries.push({ name: `${base}-print.png`, data: await png(name, tone) });
    }
  }
  return zip(entries);
}
