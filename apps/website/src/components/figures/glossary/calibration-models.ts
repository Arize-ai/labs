/**
 * Made-up models for the calibration glossary figures: 100 predictions, 20 in
 * each confidence bin (0–20%, 20–40%, ... 80–100%). Within a bin the
 * confidences are spread evenly, so the bin's mean confidence is its middle
 * (10%, 30%, ...), and `right` says how many of its 20 predictions were correct.
 * Drawn two to a row, each prediction is a square cell of a 10 × 10 grid, and
 * each row is 10 points of accuracy.
 */
export const BANDS = [0, 20, 40, 60, 80] as const;
export const PER_BAND = 20;
/** Predictions side by side in a row of a bin's stack. */
export const PER_ROW = 2;

export const MODELS = {
  over: { label: "Overconfident", say: "Accuracy is below confidence in every bin.", right: [0, 4, 6, 10, 14] },
  calibrated: { label: "Calibrated", say: "Accuracy equals confidence in every bin.", right: [2, 6, 10, 14, 18] },
  under: { label: "Underconfident", say: "Accuracy exceeds confidence in every bin.", right: [6, 10, 14, 16, 20] },
} as const;
export type ModelId = keyof typeof MODELS;

/** The middle of a bin: its predictions' mean confidence, in percent. */
export const mid = (band: number) => BANDS[band] + 10;

/** Each bin's 20 slots, filled row by row from the bottom; a slot holds a correct prediction if it's below the bin's count. */
export const SLOTS = Array.from({ length: PER_BAND }, (_, slot) => slot);
export const isCorrect = (model: ModelId, band: number, slot: number) => slot < MODELS[model].right[band];

/** Each bin's accuracy, acc(B_m), in percent. */
export const accuracy = (model: ModelId) => MODELS[model].right.map((k) => (100 * k) / PER_BAND);

/** Each bin's gap, acc(B_m) − conf(B_m), in percentage points: negative is overconfident. */
export const gaps = (model: ModelId) => accuracy(model).map((acc, band) => acc - mid(band));

/** Expected calibration error, in percent: the mean absolute gap, weighted by bin size (the bins are equal). */
export const calibrationError = (model: ModelId) => gaps(model).reduce((sum, g) => sum + Math.abs(g), 0) / BANDS.length;

/** A signed number, with a true minus sign: "−10", "+10", "0". */
export const signed = (n: number) => (n < 0 ? `−${-n}` : n > 0 ? `+${n}` : "0");

export function bandTip(model: ModelId, band: number) {
  const k = MODELS[model].right[band];
  const gap = gaps(model)[band];
  const side = gap < 0 ? ", overconfident" : gap > 0 ? ", underconfident" : "";
  return `Bin ${BANDS[band]}–${BANDS[band] + 20}% (n = ${PER_BAND})\nMean confidence: ${mid(band)}%\nAccuracy: ${accuracy(model)[band]}% (${k}/${PER_BAND})\nGap: ${signed(gap)} pp${side}`;
}
