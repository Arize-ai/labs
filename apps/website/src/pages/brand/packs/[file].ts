/**
 * Asset pack downloads: /brand/packs/arize-labs-ink.zip and so on, plus
 * /brand/packs/arize-labs-all-colours.zip. Drawn at build time; see
 * src/lib/brand-pack.ts.
 */
import type { APIRoute, GetStaticPaths } from "astro";
import { packs, renderPack, type Pack } from "../../../lib/brand-pack";

export const getStaticPaths = (() =>
  packs.map((pack) => ({ params: { file: pack.file }, props: { pack } }))) satisfies GetStaticPaths;

export const GET: APIRoute<{ pack: Pack }> = async ({ props }) => {
  const archive = await renderPack(props.pack);
  return new Response(new Uint8Array(archive), { headers: { "Content-Type": "application/zip" } });
};
