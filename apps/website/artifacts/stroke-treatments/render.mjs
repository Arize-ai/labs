// Renders one composite PNG per stroke treatment per theme: a row per
// subject, the cover at header size (960 × 600) beside the three-up blog
// card (351 × 219), and writes the viewer and the live tuner. Run from the
// repo root:
//   node artifacts/stroke-treatments/render.mjs [--round N] [treatment ...]
// or, to rewrite only the tuner without rendering PNGs:
//   node artifacts/stroke-treatments/render.mjs --tuner
// A round's PNGs are replaced only when that round is rendered in full;
// earlier rounds are left as they were. The default is the latest round.
import { readFile, readdir, writeFile, mkdir, rm } from "node:fs/promises";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { createRequire } from "node:module";

const here = dirname(fileURLToPath(import.meta.url));
const root = join(here, "../..");
const require = createRequire(import.meta.url);
const { build } = await import(join(root, "node_modules/.pnpm/rolldown@1.2.19/node_modules/rolldown/dist/index.mjs"));
const { chromium } = require(process.env.PLAYWRIGHT ?? "/Users/rick/dev/handy/node_modules/playwright");

export const SUBJECTS = [
  { kind: "sandbox", seed: "code-mode-why-your-agent-should-code" },
  { kind: "verdicts", seed: "jev-llm-judge-consistency" },
  { kind: "graph", seed: "from-observability-to-context-platform" },
];

export const TREATMENTS = [
  { id: "00-plain", name: "Plain", note: "As shipped: flat 1px rules at a fixed opacity.", t: {} },
  { id: "01-lit", name: "1 · Lit by the field", note: "Rule opacity follows the drawing's light and the card's edge fade.", t: { lit: true } },
  { id: "02-knockout", name: "2 · Knockout", note: "A paper channel under each rule, so dots stop short of it.", t: { knockout: true } },
  { id: "03-glow", name: "3 · Soft glow", note: "A blurred halo behind ink and orange rules, as on the hero's rim.", t: { glow: true } },
  { id: "04-lit-knockout", name: "1 + 2", note: "Lit, with a knockout channel that fades with it.", t: { lit: true, knockout: true } },
  { id: "05-lit-knockout-glow", name: "1 + 2 + 3", note: "Lit, knocked out, and glowing.", t: { lit: true, knockout: true, glow: true } },
  { id: "06-grain", name: "Grain", note: "The fills' kind of grain in the rule's ink: blotchy, uneven density.", t: { grain: true } },
  { id: "07-grit", name: "Grit", note: "Broken ink: small voids from thresholded noise.", t: { grit: true } },
  { id: "08-ink-spread", name: "Ink spread", note: "Edges pushed around a fraction of a unit, as on uncoated stock.", t: { spread: true } },
  { id: "09-fine-screen", name: "Fine screen", note: "The rule printed through a 45° screen at half the dot pitch.", t: { screened: true } },
  { id: "10-overprint", name: "Overprint blend", note: "Rules blended into the print: multiply on paper, screen on ink.", t: { blend: true } },
  { id: "11-reverse", name: "Reverse out", note: "Where a rule crosses printed dots it turns to paper.", t: { reverse: true } },
  { id: "12-misregister", name: "Misregistered plate", note: "A faint second impression of the rules, slightly offset.", t: { ghost: true } },
  { id: "13-lit-knockout-grain", name: "1 + 2 + grain", note: "Lit and knocked out, with grain in the ink.", t: { lit: true, knockout: true, grain: true } },
  { id: "14-lit-knockout-grit", name: "1 + 2 + grit", note: "Lit and knocked out, with broken ink.", t: { lit: true, knockout: true, grit: true } },
];

// Round 2 explores the round-1 treatments worth keeping: grit that thins ink
// gradually instead of switching it off, a slower ink-spread warble, a
// lighter knockout, and the overprint blend, alone and in combination.
const G = { scale: 0.35, amount: 0.45, softness: 0.12, depth: 0.7 };
const S = { freq: 0.09, amp: 1.3 };
const K = { width: 0.4, opacity: 0.6 };

// Settings picked in the tuner, selectable there beside the custom sliders.
export const PRESETS = [
  { name: "Preset A", t: { grit: { scale: 0.69, amount: 0.45, softness: 0.3, depth: 0.55, octaves: 4 }, spread: { freq: 0.02, amp: 2.65, octaves: 2 }, knockout: { width: 0.25, opacity: 0.55 }, blend: true } },
  { name: "Preset B", t: { grit: { scale: 0.69, amount: 0.5, softness: 0.22, depth: 0.64, octaves: 3 }, spread: { freq: 0.02, amp: 1, octaves: 2 }, knockout: { width: 0.25, opacity: 0.55 }, blend: true } },
  { name: "Preset C", t: { grit: { scale: 0.69, amount: 0.5, softness: 0.22, depth: 0.64, octaves: 3 }, spread: { freq: 0.02, amp: 1, octaves: 2 }, knockout: { width: 0.45, opacity: 0.65 }, blend: true } },
];
const pct = (x) => `${Math.round(x * 100)}%`;
const gritNote = (g) => `scale ${g.scale} · amount ${g.amount} · softness ${g.softness} · depth ${pct(g.depth)}`;
export const ROUND2 = [
  { id: "r2-g1-fine", name: "Grit · fine", note: `Soft grit at a finer grain. ${gritNote({ ...G, scale: 0.6 })}`, t: { grit: { ...G, scale: 0.6 } } },
  { id: "r2-g2-medium", name: "Grit · medium", note: `The reference grit. ${gritNote(G)}`, t: { grit: G } },
  { id: "r2-g3-coarse", name: "Grit · coarse", note: `Larger, slower voids. ${gritNote({ ...G, scale: 0.2 })}`, t: { grit: { ...G, scale: 0.2 } } },
  { id: "r2-g4-crisp", name: "Grit · crisper", note: `A narrower ramp and deeper voids, nearer round 1. ${gritNote({ ...G, softness: 0.05, depth: 0.9 })}`, t: { grit: { ...G, softness: 0.05, depth: 0.9 } } },
  { id: "r2-g5-density", name: "Grit · density only", note: `A wide ramp: no voids, just uneven ink. ${gritNote({ ...G, softness: 0.3, amount: 0.5, depth: 0.6 })}`, t: { grit: { ...G, softness: 0.3, amount: 0.5, depth: 0.6 } } },
  { id: "r2-g6-heavy", name: "Grit · heavy", note: `More of the rule thinned. ${gritNote({ ...G, amount: 0.52, depth: 0.8 })}`, t: { grit: { ...G, amount: 0.52, depth: 0.8 } } },
  { id: "r2-g7-light", name: "Grit · light", note: `Only occasional thinning. ${gritNote({ ...G, amount: 0.38, depth: 0.6 })}`, t: { grit: { ...G, amount: 0.38, depth: 0.6 } } },
  { id: "r2-s1-slow", name: "Spread · slow", note: "Warble frequency 0.05 per unit (round 1: 0.45), displacement 1.3.", t: { spread: { ...S, freq: 0.05 } } },
  { id: "r2-s2-medium", name: "Spread · medium", note: "Warble frequency 0.09 per unit, displacement 1.3. The reference spread.", t: { spread: S } },
  { id: "r2-s3-quicker", name: "Spread · quicker", note: "Warble frequency 0.16 per unit, displacement 1.3.", t: { spread: { ...S, freq: 0.16 } } },
  { id: "r2-s4-medium-deeper", name: "Spread · medium, deeper", note: "Warble frequency 0.09 per unit, displacement 2.", t: { spread: { ...S, amp: 2 } } },
  { id: "r2-s5-single-octave", name: "Spread · one octave", note: "Warble frequency 0.09, displacement 1.3, without the second, finer octave: smoother still.", t: { spread: { ...S, octaves: 1 } } },
  { id: "r2-k1-thin", name: "Knockout · thin", note: "The paper channel at 40% of round 1's width, fully opaque.", t: { knockout: { width: 0.4, opacity: 1 } } },
  { id: "r2-k2-thin-soft", name: "Knockout · thin, 60%", note: "40% width at 60% opacity: dots dim beside the rule rather than stopping. The reference knockout.", t: { knockout: K } },
  { id: "r2-k3-wide-faint", name: "Knockout · full width, 40%", note: "Round 1's width at 40% opacity.", t: { knockout: { width: 1, opacity: 0.4 } } },
  { id: "r2-k4-hairline", name: "Knockout · hairline", note: "20% width at 80% opacity: a sliver of paper either side.", t: { knockout: { width: 0.2, opacity: 0.8 } } },
  { id: "r2-b-overprint", name: "Overprint", note: "Round 1's overprint blend, for reference: multiply on paper, screen on ink.", t: { blend: true } },
  { id: "r2-c1-grit-spread", name: "Grit + spread", note: "Reference grit and reference spread.", t: { grit: G, spread: S } },
  { id: "r2-c2-grit-overprint", name: "Grit + overprint", note: "Reference grit, overprinted.", t: { grit: G, blend: true } },
  { id: "r2-c3-spread-overprint", name: "Spread + overprint", note: "Reference spread, overprinted.", t: { spread: S, blend: true } },
  { id: "r2-c4-grit-spread-overprint", name: "Grit + spread + overprint", note: "Reference grit and spread, overprinted.", t: { grit: G, spread: S, blend: true } },
  { id: "r2-c5-knockout-spread-overprint", name: "Knockout + spread + overprint", note: "Thin 60% knockout, reference spread, overprinted.", t: { knockout: K, spread: S, blend: true } },
  { id: "r2-c6-knockout-grit-overprint", name: "Knockout + grit + overprint", note: "Thin 60% knockout, reference grit, overprinted.", t: { knockout: K, grit: G, blend: true } },
  { id: "r2-c7-all", name: "All four", note: "Thin 60% knockout, reference grit and spread, overprinted.", t: { knockout: K, grit: G, spread: S, blend: true } },
  { id: "r2-c8-all-coarse-density", name: "All four · coarse density grit", note: "As All four, with coarse density-only grit (scale 0.2, softness 0.3, depth 60%).", t: { knockout: K, grit: { ...G, scale: 0.2, softness: 0.3, amount: 0.5, depth: 0.6 }, spread: S, blend: true } },
  { id: "r2-c9-all-slow-hairline", name: "All four · slow spread, hairline", note: "Hairline knockout, reference grit, slow spread (0.05), overprinted.", t: { knockout: { width: 0.2, opacity: 0.8 }, grit: G, spread: { ...S, freq: 0.05 }, blend: true } },
];

export const ROUNDS = [
  { n: 1, dir: "png", title: "Round 1 · survey", treatments: TREATMENTS },
  { n: 2, dir: "png-r2", title: "Round 2 · grit, spread, knockout, overprint", treatments: ROUND2 },
];

const bundle = await build({ input: join(root, "src/components/art/cover-art.ts"), write: false, output: { format: "iife", name: "CoverArt" } });
const coverArtJs = bundle.output[0].code;
const treatmentsJs = (await readFile(join(here, "treatments.js"), "utf8")).replace(/^export /m, "");

// The tuner offers every post's cover, then each art kind no post uses yet.
const postsDir = join(root, "src/content/posts");
const posts = [];
for (const f of (await readdir(postsDir)).filter((f) => /\.mdx?$/.test(f)).sort()) {
  const kind = (await readFile(join(postsDir, f), "utf8")).match(/^art:\s*(\S+)/m)?.[1];
  if (kind) posts.push({ kind, seed: f.replace(/\.mdx?$/, "") });
}
const artKinds = JSON.parse((await readFile(join(root, "src/components/art/cover-art.ts"), "utf8")).match(/ART_KINDS = (\[[^\]]*\])/)[1]);
const TUNER_SUBJECTS = [...posts, ...artKinds.filter((k) => !posts.some((p) => p.kind === k)).map((kind) => ({ kind, seed: kind }))];

if (process.argv.includes("--tuner")) {
  await writeFile(join(here, "tuner.html"), tuner());
  console.log(join(here, "tuner.html"));
  process.exit(0);
}

const page = `<!doctype html><html><head><meta charset="utf-8"><style>
  * { box-sizing: border-box; }
  body { margin: 0; font: 13px/1.4 ui-sans-serif, system-ui, sans-serif; }
  .light { --bg: #f6f5f2; --fg: #231f20; --accent: #ff5a1f; --rule: #d8d5ce; }
  .dark { --bg: #141213; --fg: #f6f5f2; --accent: #ff5a1f; --rule: #3a3637; }
  .sheet { display: inline-flex; flex-direction: column; gap: 24px; padding: 24px; background: color-mix(in srgb, var(--bg), var(--fg) 6%); color: var(--fg); }
  .cap { display: flex; gap: 12px; align-items: baseline; }
  .cap b { font: 600 12px/1 ui-monospace, monospace; letter-spacing: .06em; text-transform: uppercase; }
  .cap span { opacity: .7; }
  .host { display: block; background: var(--bg); border: 1px solid var(--rule); overflow: hidden; }
  .host svg { display: block; width: 100%; height: 100%; }
  .row { display: flex; gap: 24px; align-items: flex-end; }
  figure { margin: 0; display: flex; flex-direction: column; gap: 6px; }
  figcaption { font: 500 10px/1 ui-monospace, monospace; letter-spacing: .06em; text-transform: uppercase; opacity: .6; }
</style></head><body><div class="sheet" id="sheet"></div>
<script>${coverArtJs}</script><script>${treatmentsJs}</script></body></html>`;

const args = process.argv.slice(2);
const ri = args.indexOf("--round");
const roundN = ri >= 0 ? +args.splice(ri, 2)[1] : ROUNDS.at(-1).n;
const round = ROUNDS.find((r) => r.n === roundN);
if (!round) throw new Error(`No round ${roundN}`);
const only = args;
const out = join(here, round.dir);
if (!only.length) await rm(out, { recursive: true, force: true });
await mkdir(out, { recursive: true });
const browser = await chromium.launch();
const tab = await browser.newPage({ deviceScaleFactor: 2, viewport: { width: 1500, height: 1000 } });
await tab.setContent(page);

for (const tr of round.treatments) {
  if (only.length && !only.some((o) => tr.id.includes(o))) continue;
  for (const theme of ["light", "dark"]) {
    await tab.evaluate(({ subjects, tr, theme }) => {
      const sheet = document.getElementById("sheet");
      sheet.className = `sheet ${theme}`;
      let uid = 0;
      const host = (subject, w, h) => {
        const d = document.createElement("div");
        d.className = "host";
        d.style.cssText = `width:${w}px;height:${h}px`;
        d.innerHTML = window.CoverArt.coverArt(subject.seed, subject.kind);
        treat(d.querySelector("svg"), tr.t, { seed: subject.seed, kind: subject.kind, uid: `u${uid++}`, dark: theme === "dark" });
        return d;
      };
      const fig = (subject, w, h, label) => {
        const f = document.createElement("figure");
        f.append(host(subject, w, h));
        const c = document.createElement("figcaption");
        c.textContent = label;
        f.append(c);
        return f;
      };
      sheet.innerHTML = `<div class="cap"><b>${tr.name}</b><span>${tr.note}</span></div>`;
      for (const subject of subjects) {
        const row = document.createElement("div");
        row.className = "row";
        row.append(fig(subject, 960, 600, `${subject.kind} · header 960 × 600`), fig(subject, 351, 219, "blog card, three-up · 351 × 219"));
        sheet.append(row);
      }
    }, { subjects: SUBJECTS, tr, theme });
    const file = join(out, `${tr.id}-${theme}.png`);
    await tab.locator("#sheet").screenshot({ path: file });
    console.log(file);
  }
}
await browser.close();
await writeFile(join(here, "index.html"), viewer(ROUNDS.flatMap((r) => r.treatments.map(({ id, name, note }) => ({ id, name, note, round: r.n, dir: r.dir })))));
await writeFile(join(here, "tuner.html"), tuner());

function viewer(list) {
  const rounds = ROUNDS.map(({ n, title }) => ({ n, title }));
  return `<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Stroke treatments</title>
<style>
  :root { --bg: #e6e3dd; --fg: #231f20; --dim: #6b6663; --line: #cfcbc3; color-scheme: light; }
  :root[data-theme="dark"] { --bg: #1f1d1e; --fg: #f6f5f2; --dim: #9b958d; --line: #3a3637; color-scheme: dark; }
  * { box-sizing: border-box; }
  body { margin: 0; background: var(--bg); color: var(--fg); font: 14px/1.4 ui-sans-serif, system-ui, sans-serif; }
  header { position: sticky; top: 0; z-index: 1; display: flex; flex-wrap: wrap; gap: 8px 16px; align-items: center; padding: 10px 16px; background: var(--bg); border-bottom: 1px solid var(--line); }
  .title { display: flex; gap: 12px; align-items: baseline; flex: 1 1 auto; min-width: 0; }
  .title b { font: 600 13px/1 ui-monospace, monospace; letter-spacing: .06em; text-transform: uppercase; white-space: nowrap; }
  .title span { color: var(--dim); }
  .peek { font: 600 11px/1 ui-monospace, monospace; letter-spacing: .06em; text-transform: uppercase; padding: 3px 6px; border-radius: 3px; background: var(--fg); color: var(--bg); }
  .peek[hidden] { display: none; }
  .count { font: 12px ui-monospace, monospace; color: var(--dim); white-space: nowrap; }
  button, select { font: inherit; color: var(--fg); background: transparent; border: 1px solid var(--line); border-radius: 4px; padding: 4px 10px; cursor: pointer; }
  a { color: inherit; }
  .seg { display: inline-flex; }
  .seg button { border-radius: 0; }
  .seg button + button { border-left: 0; }
  .seg button:first-child { border-radius: 4px 0 0 4px; }
  .seg button:last-child { border-radius: 0 4px 4px 0; }
  .seg button[aria-pressed="true"] { background: var(--fg); color: var(--bg); }
  .keys { color: var(--dim); font-size: 12px; white-space: nowrap; }
  main { padding: 16px; }
  img { display: block; width: 100%; max-width: 1400px; height: auto; margin: 0 auto; }
</style></head><body>
<header>
  <div class="title"><span class="peek" id="peek" hidden>Plain</span><b id="name"></b><span id="note"></span></div>
  <div class="seg" role="group" aria-label="Round" id="rounds"></div>
  <select id="pick" aria-label="Treatment"></select>
  <span class="count" id="count"></span>
  <div class="seg" role="group" aria-label="Theme"><button data-theme="light">Light</button><button data-theme="dark">Dark</button></div>
  <a href="tuner.html" class="keys">Live tuner</a>
  <span class="keys">← → treatment · [ ] round · T theme · hold P for plain</span>
</header>
<main><img id="img" alt=""></main>
<script>
  const list = ${JSON.stringify(list)};
  const rounds = ${JSON.stringify(rounds)};
  const $ = (id) => document.getElementById(id);
  const pick = $("pick");
  for (const r of rounds) {
    const g = document.createElement("optgroup");
    g.label = r.title;
    list.forEach((t, i) => { if (t.round === r.n) g.append(new Option(t.name, i)); });
    pick.append(g);
    const b = document.createElement("button");
    b.textContent = "Round " + r.n;
    b.title = r.title;
    b.dataset.round = r.n;
    b.addEventListener("click", () => go({ i: list.findIndex((t) => t.round === r.n) }));
    $("rounds").append(b);
  }
  const src = (t, theme) => t.dir + "/" + t.id + "-" + theme + ".png";
  let state = { i: 0, theme: "light" };
  // Holding P shows the plain rules without changing the selection.
  let peeking = false;
  const read = () => {
    const [id, theme] = location.hash.slice(1).split("/");
    const i = list.findIndex((t) => t.id === id);
    state = { i: i < 0 ? 0 : i, theme: theme === "dark" ? "dark" : "light" };
  };
  const inRound = () => list.map((t, i) => i).filter((i) => list[i].round === list[state.i].round);
  const step = (d) => { const ix = inRound(); const k = ix.indexOf(state.i); return ix[(k + d + ix.length) % ix.length]; };
  const render = () => {
    const t = list[state.i];
    const shown = peeking ? list[0] : t;
    const ix = inRound();
    $("peek").hidden = !peeking || state.i === 0;
    $("name").textContent = t.name;
    $("note").textContent = t.note;
    $("count").textContent = (ix.indexOf(state.i) + 1) + " / " + ix.length;
    pick.value = state.i;
    $("img").src = src(shown, state.theme);
    $("img").alt = shown.name + ", " + state.theme + " theme";
    document.documentElement.dataset.theme = state.theme;
    for (const b of document.querySelectorAll("button[data-theme]")) b.setAttribute("aria-pressed", b.dataset.theme === state.theme);
    for (const b of document.querySelectorAll("button[data-round]")) b.setAttribute("aria-pressed", +b.dataset.round === t.round);
    // Warm the neighbours so arrowing is instant.
    for (const d of [-1, 1]) new Image().src = src(list[step(d)], state.theme);
    new Image().src = src(t, state.theme === "dark" ? "light" : "dark");
    for (const th of ["light", "dark"]) new Image().src = src(list[0], th);
  };
  const go = (next) => { state = { ...state, ...next }; history.replaceState(null, "", "#" + list[state.i].id + "/" + state.theme); render(); };
  const roundStep = (d) => {
    const k = rounds.findIndex((r) => r.n === list[state.i].round);
    const r = rounds[(k + d + rounds.length) % rounds.length];
    return list.findIndex((t) => t.round === r.n);
  };
  addEventListener("keydown", (e) => {
    if (e.metaKey || e.ctrlKey || e.altKey || e.target === pick) return;
    if (e.key === "ArrowRight" || e.key === "ArrowDown") go({ i: step(1) });
    else if (e.key === "ArrowLeft" || e.key === "ArrowUp") go({ i: step(-1) });
    else if (e.key === "]") go({ i: roundStep(1) });
    else if (e.key === "[") go({ i: roundStep(-1) });
    else if (e.key === "p" || e.key === "P") { if (!peeking) { peeking = true; render(); } }
    else if (e.key === "t" || e.key === "T") go({ theme: state.theme === "dark" ? "light" : "dark" });
    else return;
    e.preventDefault();
  });
  const unpeek = () => { if (peeking) { peeking = false; render(); } };
  addEventListener("keyup", (e) => { if (e.key === "p" || e.key === "P") unpeek(); });
  // A release that happens outside the window never arrives as keyup.
  addEventListener("blur", unpeek);
  pick.addEventListener("change", () => { go({ i: +pick.value }); pick.blur(); });
  for (const b of document.querySelectorAll("button[data-theme]")) b.addEventListener("click", () => go({ theme: b.dataset.theme }));
  addEventListener("hashchange", () => { read(); render(); });
  read();
  render();
</script></body></html>\n`;
}

/** A standalone page that renders the covers live, with every round-2 parameter on a slider. */
function tuner() {
  const controls = [
    { group: "grit", label: "Grit", params: [
      ["scale", "Scale", 0.08, 1, 0.01, G.scale, "noise frequency per unit; lower is larger voids"],
      ["amount", "Amount", 0.25, 0.65, 0.01, G.amount, "how much of the rule thins"],
      ["softness", "Softness", 0.01, 0.4, 0.01, G.softness, "width of the ramp from full ink to void"],
      ["depth", "Depth", 0, 1, 0.01, G.depth, "how much ink a void removes at most"],
      ["octaves", "Octaves", 1, 4, 1, 2, "layers of finer noise"],
    ] },
    { group: "spread", label: "Ink spread", params: [
      ["freq", "Frequency", 0.01, 0.5, 0.005, S.freq, "warble frequency per unit; round 1 was 0.45"],
      ["amp", "Displacement", 0, 4, 0.05, S.amp, "how far edges move, in units"],
      ["octaves", "Octaves", 1, 4, 1, 2, "layers of finer warble"],
    ] },
    { group: "knockout", label: "Knockout", params: [
      ["width", "Width", 0.05, 1.5, 0.05, K.width, "fraction of round 1's channel width"],
      ["opacity", "Opacity", 0.05, 1, 0.05, K.opacity, "how much the paper channel covers the dots"],
    ] },
    { group: "blend", label: "Overprint", params: [
      ["strength", "Strength", 0, 2, 0.05, 1.4, "1 is a single multiply/screen pass; above 1 adds a second pass"],
    ] },
  ];
  return `<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Stroke tuner</title>
<style>
  :root { --ui-bg: #e6e3dd; --ui-fg: #231f20; --ui-dim: #6b6663; --ui-line: #cfcbc3; color-scheme: light; }
  :root[data-theme="dark"] { --ui-bg: #1f1d1e; --ui-fg: #f6f5f2; --ui-dim: #9b958d; --ui-line: #3a3637; color-scheme: dark; }
  * { box-sizing: border-box; }
  body { margin: 0; background: var(--ui-bg); color: var(--ui-fg); font: 13px/1.4 ui-sans-serif, system-ui, sans-serif; display: grid; grid-template-columns: 300px 1fr; min-height: 100vh; }
  aside { position: sticky; top: 0; height: 100vh; overflow-y: auto; padding: 16px; border-right: 1px solid var(--ui-line); display: flex; flex-direction: column; gap: 16px; }
  #controls { display: flex; flex-direction: column; gap: 12px; }
  fieldset { border: 1px solid var(--ui-line); border-radius: 6px; padding: 8px 12px 12px; margin: 0; display: flex; flex-direction: column; gap: 8px; }
  fieldset[data-off] .param { opacity: .4; }
  legend { font: 600 12px/1 ui-monospace, monospace; letter-spacing: .06em; text-transform: uppercase; padding: 0 4px; display: flex; gap: 6px; align-items: center; }
  .param { display: grid; grid-template-columns: 1fr auto; gap: 2px 8px; }
  .param label { font-weight: 500; }
  .param output { font: 12px ui-monospace, monospace; }
  .param input { grid-column: 1 / -1; width: 100%; }
  .param small { grid-column: 1 / -1; color: var(--ui-dim); font-size: 11px; }
  .row { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; }
  button, select { font: inherit; color: var(--ui-fg); background: transparent; border: 1px solid var(--ui-line); border-radius: 4px; padding: 4px 10px; cursor: pointer; }
  a { color: inherit; }
  .seg { display: flex; }
  .seg button { flex: 1; border-radius: 0; }
  .seg button + button { border-left: 0; }
  .seg button:first-child { border-radius: 4px 0 0 4px; }
  .seg button:last-child { border-radius: 0 4px 4px 0; }
  .seg button[aria-pressed="true"] { background: var(--ui-fg); color: var(--ui-bg); }
  fieldset:disabled { opacity: .55; }
  pre { margin: 0; padding: 8px; border: 1px solid var(--ui-line); border-radius: 4px; font: 11px/1.4 ui-monospace, monospace; white-space: pre-wrap; word-break: break-all; }
  main { padding: 16px; display: flex; flex-direction: column; gap: 16px; min-width: 0; }
  .light { --bg: #f6f5f2; --fg: #231f20; --accent: #ff5a1f; --rule: #d8d5ce; }
  .dark { --bg: #141213; --fg: #f6f5f2; --accent: #ff5a1f; --rule: #3a3637; }
  .stage { display: flex; gap: 16px; align-items: flex-end; flex-wrap: wrap; padding: 16px; background: color-mix(in srgb, var(--bg), var(--fg) 6%); }
  .host { background: var(--bg); border: 1px solid var(--rule); overflow: hidden; }
  .host svg { display: block; width: 100%; height: 100%; }
  .stage > figure:first-child { flex: 1 1 100%; }
  .big { width: 100%; max-width: 960px; aspect-ratio: 400 / 250; }
  .card { width: 351px; height: 219px; }
  .zoom { width: 351px; height: 219px; position: relative; }
  .zoom svg { position: absolute; width: 400%; height: 400%; left: var(--zx, -150%); top: var(--zy, -150%); }
  figure { margin: 0; display: flex; flex-direction: column; gap: 6px; }
  figcaption { font: 500 10px/1 ui-monospace, monospace; letter-spacing: .06em; text-transform: uppercase; color: var(--fg); opacity: .6; }
  @media (max-width: 760px) { body { grid-template-columns: 1fr; } aside { position: static; height: auto; border-right: 0; border-bottom: 1px solid var(--ui-line); } }
</style></head><body>
<aside>
  <div class="row">
    <select id="subject" aria-label="Subject">${TUNER_SUBJECTS.map((s, i) => `<option value="${i}">${s.kind} · ${s.seed}</option>`).join("")}</select>
    <button id="theme">Theme</button>
    <button id="reset">Reset</button>
    <a href="index.html">Batches</a>
  </div>
  <div class="seg" role="group" aria-label="Mode" id="modes"></div>
  <div id="controls"></div>
  <div><div class="row" style="justify-content: space-between"><b>Settings</b><button id="copy">Copy</button></div><pre id="json"></pre></div>
  <small style="color: var(--ui-dim)">Settings live in the URL; paste it back to have them rendered as a batch. ← → switch mode, ↑ ↓ switch subject (outside a control) · hold P for plain. Presets show their values but can't be edited.</small>
</aside>
<main id="main"></main>
<script>${coverArtJs}</script><script>${treatmentsJs}</script>
<script>
  const controls = ${JSON.stringify(controls)};
  const SUBJECTS = ${JSON.stringify(TUNER_SUBJECTS)};
  const PRESETS = ${JSON.stringify(PRESETS)};
  const MODES = ["Custom", ...PRESETS.map((p) => p.name)];
  const defaults = { mode: 0, subject: 0, theme: "light", on: { grit: true, spread: true, knockout: false, blend: true } };
  for (const c of controls) for (const [k, , , , , v] of c.params) defaults[c.group + "." + k] = v;
  let state = structuredClone(defaults);
  const $ = (id) => document.getElementById(id);
  try { const h = JSON.parse(decodeURIComponent(location.hash.slice(1))); state = { ...state, ...h, on: { ...state.on, ...h.on } }; } catch {}
  if (!SUBJECTS[state.subject]) state.subject = 0;
  const box = $("controls");
  for (const c of controls) {
    const fs = document.createElement("fieldset");
    fs.dataset.group = c.group;
    fs.innerHTML = '<legend><input type="checkbox" id="on-' + c.group + '"><label for="on-' + c.group + '">' + c.label + '</label></legend>';
    for (const [k, label, min, max, step, , help] of c.params) {
      const id = c.group + "." + k;
      const d = document.createElement("div");
      d.className = "param";
      d.innerHTML = '<label for="' + id + '">' + label + '</label><output id="o-' + id + '"></output><input type="range" id="' + id + '" min="' + min + '" max="' + max + '" step="' + step + '"><small>' + help + '</small>';
      fs.append(d);
    }
    box.append(fs);
  }
  const modes = $("modes");
  MODES.forEach((m, i) => {
    const b = document.createElement("button");
    b.textContent = m;
    b.addEventListener("click", () => { state.mode = i; sync(); });
    modes.append(b);
  });
  const treatment = () => {
    if (state.mode > 0) return PRESETS[state.mode - 1].t;
    const t = {};
    for (const c of controls) {
      if (!state.on[c.group]) continue;
      if (!c.params.length) { t[c.group] = true; continue; }
      t[c.group] = Object.fromEntries(c.params.map(([k]) => [k, +state[c.group + "." + k]]));
    }
    return t;
  };
  const svgCache = new Map();
  let peeking = false, uid = 0, pending = false;
  const host = (cls, t, dark) => {
    const s = SUBJECTS[state.subject];
    const key = s.seed;
    if (!svgCache.has(key)) svgCache.set(key, window.CoverArt.coverArt(s.seed, s.kind));
    const d = document.createElement("div");
    d.className = "host " + cls;
    d.innerHTML = svgCache.get(key);
    treat(d.querySelector("svg"), t, { seed: s.seed, kind: s.kind, uid: "t" + uid++, dark });
    return d;
  };
  const fig = (node, label) => { const f = document.createElement("figure"); f.append(node); const c = document.createElement("figcaption"); c.textContent = label; f.append(c); return f; };
  let zoom = { x: -150, y: -150 };
  const draw = () => {
    pending = false;
    const t = peeking ? {} : treatment();
    const dark = state.theme === "dark";
    document.documentElement.dataset.theme = state.theme;
    const stage = document.createElement("div");
    stage.className = "stage " + state.theme;
    const z = host("zoom", t, dark);
    z.style.setProperty("--zx", zoom.x + "%"); z.style.setProperty("--zy", zoom.y + "%");
    stage.append(fig(host("big", t, dark), SUBJECTS[state.subject].kind + " · header"), fig(host("card", t, dark), "blog card, three-up"), fig(z, "4× detail · click the header to move"));
    $("main").replaceChildren(stage);
    stage.querySelector(".big").addEventListener("click", (e) => {
      const r = e.currentTarget.getBoundingClientRect();
      zoom = { x: -(((e.clientX - r.left) / r.width) * 400 - 50), y: -(((e.clientY - r.top) / r.height) * 400 - 50) };
      schedule();
    });
  };
  const schedule = () => { if (!pending) { pending = true; requestAnimationFrame(draw); } };
  const sync = () => {
    const preset = state.mode > 0 ? PRESETS[state.mode - 1].t : null;
    modes.querySelectorAll("button").forEach((b, i) => b.setAttribute("aria-pressed", i === state.mode));
    for (const c of controls) {
      const on = preset ? !!preset[c.group] : !!state.on[c.group];
      $("on-" + c.group).checked = on;
      $("on-" + c.group).disabled = !!preset;
      const fs = document.querySelector('fieldset[data-group="' + c.group + '"]');
      fs.disabled = !!preset;
      if (on) delete fs.dataset.off; else fs.dataset.off = "";
      for (const [k] of c.params) {
        const id = c.group + "." + k;
        const v = preset ? (preset[c.group]?.[k] ?? state[id]) : state[id];
        $(id).value = v;
        $("o-" + id).textContent = (+v).toFixed(k === "octaves" ? 0 : 2);
      }
    }
    $("subject").value = state.subject;
    $("json").textContent = JSON.stringify(treatment());
    history.replaceState(null, "", "#" + encodeURIComponent(JSON.stringify(state)));
    schedule();
  };
  box.addEventListener("input", (e) => {
    if (e.target.type === "checkbox") state.on[e.target.id.slice(3)] = e.target.checked;
    else state[e.target.id] = +e.target.value;
    sync();
  });
  $("subject").addEventListener("change", (e) => { state.subject = +e.target.value; sync(); });
  $("theme").addEventListener("click", () => { state.theme = state.theme === "dark" ? "light" : "dark"; sync(); });
  $("reset").addEventListener("click", () => { state = { ...structuredClone(defaults), mode: state.mode, subject: state.subject, theme: state.theme }; sync(); });
  $("copy").addEventListener("click", () => navigator.clipboard?.writeText($("json").textContent));
  addEventListener("keydown", (e) => {
    if ((e.key === "ArrowLeft" || e.key === "ArrowRight") && !e.metaKey && !e.ctrlKey && !e.altKey && !["INPUT", "SELECT"].includes(e.target.tagName)) {
      state.mode = (state.mode + (e.key === "ArrowRight" ? 1 : -1) + MODES.length) % MODES.length;
      e.preventDefault();
      sync();
    }
    if ((e.key === "ArrowUp" || e.key === "ArrowDown") && !e.metaKey && !e.ctrlKey && !e.altKey && !["INPUT", "SELECT"].includes(e.target.tagName)) {
      state.subject = (state.subject + (e.key === "ArrowDown" ? 1 : -1) + SUBJECTS.length) % SUBJECTS.length;
      e.preventDefault();
      sync();
    }
  });
  addEventListener("keydown", (e) => { if ((e.key === "p" || e.key === "P") && !peeking && e.target.tagName !== "SELECT") { peeking = true; schedule(); } });
  const unpeek = () => { if (peeking) { peeking = false; schedule(); } };
  addEventListener("keyup", (e) => { if (e.key === "p" || e.key === "P") unpeek(); });
  addEventListener("blur", unpeek);
  sync();
</script></body></html>\n`;
}
