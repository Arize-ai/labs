/**
 * Asset packs: the brand artwork as ZIP files, one per colour (the four core
 * colours and the merch colours), plus bundles, for merch and print. Drawn at build time from the SVGs
 * by /brand/packs/[file].ts, so they can't drift from the artwork.
 *
 * Each colour holds the lockup, mark and wordmark as an SVG and as a
 * transparent PNG big enough to fill a full-front print (12 × 16 in) at
 * 300 dpi, so print-on-demand editors such as Fourthwall don't flag it as
 * low quality at any placement.
 */
import { art, colors, merchColors, type ArtworkName } from "./brand";
import { artworkSvg, renderArtwork } from "./brand-raster";
import { withBase } from "./url";
import { zip, type ZipEntry } from "./zip";

/** Print resolution, in dots per inch. */
export const PRINT_DPI = 300;
/** Pixels along each PNG's longer edge: 16 in at 300 dpi. */
export const PRINT_LONG_EDGE = 4800;

export interface PackTone {
  id: string;
  label: string;
  hex: string;
  /** Which grounds or garments this colour is for. */
  use: string;
  /** A ground it prints well on, for previews. */
  ground: string;
  group: "core" | "merch";
}

/** The core colours, in the order the guidelines list them. */
export const coreTones: PackTone[] = [
  { id: "ink", label: "Ink", hex: colors.ink, use: "light grounds and garments", ground: colors.paper },
  { id: "paper", label: "Paper", hex: colors.paper, use: "dark grounds and garments", ground: colors.ink },
  { id: "white", label: "White", hex: colors.white, use: "dark garments, where paper reads too warm", ground: "#1E2B4A" },
  { id: "black", label: "Black", hex: colors.black, use: "light garments, where a process needs pure black", ground: "#C9C7C3" },
].map((tone) => ({ ...tone, group: "core" as const }));

export const merchTones: PackTone[] = merchColors.map(({ id, name, hex, ground, on }) => ({
  id,
  label: name,
  hex,
  use: `garments in ${on}`,
  ground,
  group: "merch" as const,
}));

export const packTones: PackTone[] = [...coreTones, ...merchTones];

export interface Pack {
  /** File name, and the last segment of its URL under /brand/packs/. */
  file: string;
  label: string;
  tones: PackTone[];
}

/** Where each pack is served. */
export const packUrl = (pack: Pack) => withBase(`/brand/packs/${pack.file}`);

/** One pack per colour, keyed by the colour's id. */
export const tonePacks = new Map<string, Pack>(
  packTones.map((tone) => [tone.id, { file: `arize-labs-${tone.id}.zip`, label: tone.label, tones: [tone] }]),
);

/** Bundles of several colours. */
export const bundles: Pack[] = [
  { file: "arize-labs-core-colours.zip", label: "Core colours", tones: coreTones },
  { file: "arize-labs-merch-colours.zip", label: "Merch colours", tones: merchTones },
  { file: "arize-labs-all-colours.zip", label: "All colours", tones: packTones },
];

export const packs: Pack[] = [...tonePacks.values(), ...bundles];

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
  const nameWidth = Math.max(...artworks.map((name) => name.length));
  const sizes = artworks.map((name) => {
    const { w, h } = art[name].viewBox;
    const scale = PRINT_LONG_EDGE / Math.max(w, h);
    const [pw, ph] = [Math.round(w * scale), Math.round(h * scale)];
    return `  ${name.padEnd(nameWidth)} ${pw} × ${ph} px  (${inches(pw)} × ${inches(ph)} in at ${PRINT_DPI} dpi)`;
  });
  const width = Math.max(...pack.tones.map((t) => t.label.length));
  const tones = pack.tones.map((t) => `  ${t.label.padEnd(width)} ${t.hex}  for ${t.use}`);
  return [
    `Arize Labs asset pack: ${pack.label.toLowerCase()}`,
    "",
    "Each colour folder holds the lockup, mark, wordmark (stacked) and",
    "wordmark-line (\"arize labs\" on one line) as:",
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

/** Each archive is built once, so the brand page can read its size and the route reuse it. */
const archives = new Map<string, Promise<Buffer>>();
export function renderPack(pack: Pack): Promise<Buffer> {
  if (!archives.has(pack.file)) archives.set(pack.file, buildPack(pack));
  return archives.get(pack.file)!;
}

/** A file size for download labels, such as "10.4 MB". */
export const formatSize = (bytes: number) =>
  bytes >= 1e6 ? `${(bytes / 1e6).toFixed(1)} MB` : `${Math.max(1, Math.round(bytes / 1e3))} KB`;

async function buildPack(pack: Pack): Promise<Buffer> {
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
