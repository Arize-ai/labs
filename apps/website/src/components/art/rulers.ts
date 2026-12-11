/**
 * The corner rulers around cover art on post cards (see RulerFrame.astro),
 * in CSS pixels. `inset` is the clear perimeter between the card edge and
 * the ruler lines, and `fade` how far inside them the dots fade in. Each
 * corner has two arms: `X` runs along the top or bottom edge, `Y` along the
 * side. 0 leaves an arm out.
 */
export interface Rulers {
  inset: number;
  fade: number;
  tlX: number; tlY: number;
  trX: number; trY: number;
  brX: number; brY: number;
  blX: number; blY: number;
}

export const CORNERS = ["tl", "tr", "br", "bl"] as const;

/**
 * How cover art is framed: "ticks" is the contact-sheet card's corner ticks
 * (.tick-card, as on the landing page's pillars); "rulers" is the corner
 * rulers below, with the dots faded out before them.
 */
export type Frame = "ticks" | "rulers";
export const DEFAULT_FRAME: Frame = "ticks";

export const DEFAULT_RULERS: Rulers = {
  inset: 12,
  fade: 40,
  tlX: 56, tlY: 36,
  trX: 56, trY: 36,
  brX: 56, brY: 36,
  blX: 56, blY: 36,
};

/** The custom properties RulerFrame reads, e.g. `--ruler-tl-x: 56px`. */
export function rulerVars(rulers: Partial<Rulers> = {}): Record<string, string> {
  const r = { ...DEFAULT_RULERS, ...rulers };
  const vars: Record<string, string> = { "--ruler-inset": `${r.inset}px`, "--ruler-fade": `${r.fade}px` };
  for (const c of CORNERS) {
    vars[`--ruler-${c}-x`] = `${r[`${c}X`]}px`;
    vars[`--ruler-${c}-y`] = `${r[`${c}Y`]}px`;
  }
  return vars;
}
