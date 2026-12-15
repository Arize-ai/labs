/**
 * PNG copies of the brand artwork, for places that can't take an SVG. Drawn
 * at build time from the SVGs by /brand/[file].ts, so they can't drift from
 * the artwork.
 *
 * Each is cropped to the artwork, like the SVG, on a transparent ground. A
 * raster can't be recoloured, so each comes in ink (for light grounds) and
 * paper (for dark ones). There are no JPEGs: the format has no transparency.
 */
import sharp from "sharp";
import { art, colors, type ArtworkName } from "./brand";

export type Tone = "ink" | "paper";

export interface Raster {
  /** File name, and the last segment of its URL under /brand/. */
  file: string;
  name: ArtworkName;
  tone: Tone;
}

/** Pixels along the artwork's longer edge. */
const LONG_EDGE = 2000;
/** The fill the SVG artwork is drawn in. */
const ART_FILL = "#000000";

const names = Object.keys(art) as ArtworkName[];
const tones: Tone[] = ["ink", "paper"];

export const rasters: Raster[] = names.flatMap((name) =>
  tones.map((tone) => ({ file: art[name].file.replace(/\.svg$/, `-${tone}.png`), name, tone })),
);

export async function renderRaster({ file, name, tone }: Raster): Promise<Buffer> {
  try {
    return await renderArtwork(name, colors[tone], LONG_EDGE);
  } catch (error) {
    throw new Error(`${file}: ${(error as Error).message}`);
  }
}

/** The artwork as a standalone SVG, filled with `hex`. */
export function artworkSvg(name: ArtworkName, hex: string, size?: { width: number; height: number }): string {
  const { viewBox: vb, body } = art[name];
  if (!body.includes(ART_FILL)) throw new Error(`expected the ${name} artwork to be filled with ${ART_FILL}`);
  const dims = size ? ` width="${size.width}" height="${size.height}"` : "";
  return (
    `<svg xmlns="http://www.w3.org/2000/svg"${dims} viewBox="${vb.x} ${vb.y} ${vb.w} ${vb.h}">` +
    `<title>Arize Labs ${name}</title>${body.replaceAll(ART_FILL, hex)}</svg>`
  );
}

/**
 * The artwork as a transparent PNG, `longEdge` pixels along its longer side.
 * With `dpi`, the file records that density, so print tools read its size
 * in inches.
 */
export async function renderArtwork(name: ArtworkName, hex: string, longEdge: number, dpi?: number): Promise<Buffer> {
  const vb = art[name].viewBox;
  const scale = longEdge / Math.max(vb.w, vb.h);
  const svg = artworkSvg(name, hex, { width: Math.round(vb.w * scale), height: Math.round(vb.h * scale) });
  // Rasterise at the SVG's own pixel size: density stays at librsvg's 72 so the
  // width and height above are the output size; withDensity only sets metadata.
  const image = sharp(Buffer.from(svg));
  return (dpi ? image.withDensity(dpi) : image).png({ compressionLevel: 9 }).toBuffer();
}
