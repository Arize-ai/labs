/**
 * Illustrative data for the auto-accept figure: 1,000 verdicts from an LLM judge, in ten bins of
 * confidence from 50% to 100%. Two judges give the same confidence scores; they differ only in how
 * often they're right at each one. The calibrated judge is right as often as it says. The
 * overconfident one's accuracy rises only slowly with its confidence: at 97.5% confidence it's
 * right about 81% of the time.
 */
export const BIN_LOW = [50, 55, 60, 65, 70, 75, 80, 85, 90, 95] as const;
export const COUNTS = [30, 30, 40, 50, 60, 70, 90, 120, 190, 320] as const;
export const TOTAL = COUNTS.reduce((sum, n) => sum + n, 0);
if (TOTAL !== 1000) throw new Error("auto-accept: expected 1,000 verdicts");

export const CUTOFFS = [70, 80, 90, 95] as const;
export type Cutoff = (typeof CUTOFFS)[number];

export const JUDGES = {
  calibrated: { label: "Calibrated judge", accuracy: (confidence: number) => confidence },
  over: { label: "Overconfident judge", accuracy: (confidence: number) => 0.5 + 0.65 * (confidence - 0.5) },
} as const;
export type JudgeId = keyof typeof JUDGES;

export interface Outcome {
  /** Verdicts at or above the cutoff, accepted without review. */
  accepted: number;
  /** Errors among them that the confidence scores promise: the sum of 1 − confidence. */
  expected: number;
  /** Errors among them, judge by judge. */
  actual: Record<JudgeId, number>;
}

export function outcome(cutoff: number): Outcome {
  let accepted = 0;
  let expected = 0;
  const actual = { calibrated: 0, over: 0 };
  BIN_LOW.forEach((low, i) => {
    if (low < cutoff) return;
    const n = COUNTS[i];
    const confidence = (low + 2.5) / 100;
    accepted += n;
    expected += n * (1 - confidence);
    for (const id of Object.keys(JUDGES) as JudgeId[]) actual[id] += n * (1 - JUDGES[id].accuracy(confidence));
  });
  return {
    accepted,
    expected: Math.round(expected),
    actual: { calibrated: Math.round(actual.calibrated), over: Math.round(actual.over) },
  };
}

/** Widths on the 1,000-verdict bar, in percent. */
export const pct = (n: number) => `${(100 * n) / TOTAL}%`;

export const fmt = (n: number) => n.toLocaleString("en-US");

export function rowTip(cutoff: number, id: JudgeId) {
  const o = outcome(cutoff);
  return `${JUDGES[id].label}, cutoff ${cutoff}%\nAuto-accepted: ${fmt(o.accepted)}\nErrors expected: ${o.expected}\nErrors that got through: ${o.actual[id]}\nSent to people: ${fmt(TOTAL - o.accepted)}`;
}
