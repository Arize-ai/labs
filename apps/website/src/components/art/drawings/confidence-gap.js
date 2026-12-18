// Three decision models rise from a shared baseline to very different heights:
// same accuracy, very different rates of confident mistakes. The tallest (the
// worst) is the one orange mark, and a faint line climbs across the tops.
export const about = {
  prompt: "Three stems from one baseline, equal footing, climbing to very different heights; the tallest is orange.",
  seed: "decision-models-perplexity",
  engine: "cover-art KIT",
};

export default function draw(g, _rand, _seed, k) {
  const { X0, X1, Y0, Y1, clamp, solid, glow, sdPolyline, polyD, num } = k;

  const baseY = Y1 - 4;
  const maxH = baseY - (Y0 + 10);

  const H_LOW = 0.12;
  const H_HIGH = 1;
  const H_MID = (H_LOW + H_HIGH) / 2;
  const stems = [
    { u: 0.46, h: H_LOW }, // Gemini
    { u: 0.5, h: H_MID }, // Jev
    { u: 0.54, h: H_HIGH }, // Luna, the worst
  ].map((s, i, all) => {
    const x = X0 + (X1 - X0) * s.u;
    const topY = baseY - s.h * maxH;
    return { x, topY, worst: i === all.length - 1 };
  });

  const r = 5;

  g.print((x, y) => {
    let ink = 0;
    let sig = 0;
    for (const s of stems) {
      const stemD = sdPolyline(x, y, [[s.x, baseY], [s.x, s.topY]]);
      const dotD = Math.hypot(x - s.x, y - s.topY) - r;
      // Light from the upper left.
      const shade = 1 - 0.28 * clamp((x - (s.x - r)) / (2 * r)) * clamp((y - (s.topY - r)) / (2 * r));
      const dotLight = solid(dotD) * shade + 0.34 * glow(dotD, 7);
      const stemGlow = 0.34 * glow(stemD, 3);
      if (s.worst) {
        sig = Math.max(sig, dotLight);
        ink = Math.max(ink, stemGlow);
      } else {
        ink = Math.max(ink, Math.max(dotLight, stemGlow));
      }
    }
    return [ink, sig];
  });

  g.line(polyD(stems.map((s) => [s.x, s.topY])), "soft", { width: 1.25 });
  for (const s of stems) {
    g.line(`M${num(s.x)} ${num(baseY)}V${num(s.topY)}`, s.worst ? "ink" : "soft");
  }
  g.line(`M${num(stems[0].x - 14)} ${num(baseY) + 0.5}H${num(stems[2].x + 14)}`, "faint");
}
