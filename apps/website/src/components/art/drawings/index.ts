/**
 * The drawings in this folder, by file name. Each file's default export is
 * `function draw(g, rand, seed, k)`; cover-art.ts runs it in place of a
 * style when a post sets `art: <file name>`.
 */
const modules = import.meta.glob<{ default: (...args: never[]) => void }>("./*.js", { eager: true });

export const DRAWINGS: Record<string, (...args: never[]) => void> = Object.fromEntries(
  Object.entries(modules).map(([path, m]) => [path.slice(2, -3), m.default]),
);
