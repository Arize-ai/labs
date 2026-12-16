/** Keep the authored, finished diagram before a scene starts changing its
 * labels, geometry and visibility. Static diagrams can be copied as-is. */
const finished = new WeakMap<HTMLElement, SVGSVGElement>();

export function captureDiagram(figure: HTMLElement) {
  const svg = figure.querySelector<SVGSVGElement>("svg.d-svg");
  if (svg) finished.set(figure, figureCopy(svg));
}

/** A non-interactive copy. SVG paint servers still resolve to the live
 * diagram, so the copy must not define the same IDs a second time. */
export function figureCopy<T extends HTMLElement | SVGSVGElement>(source: T): T {
  const copy = source.cloneNode(true) as T;
  copy.removeAttribute("id");
  copy.removeAttribute("data-lb-ready");
  copy.setAttribute("aria-hidden", "true");
  copy.setAttribute("inert", "");
  copy.querySelectorAll("[id]").forEach((el) => el.removeAttribute("id"));
  // cloneNode copies the initial selection, even after a reader switches variants.
  const selects = source.querySelectorAll("select");
  copy.querySelectorAll("select").forEach((el, i) => (el.value = selects[i].value));
  return copy;
}

export function figurePreview(figure: HTMLElement) {
  const snapshot = finished.get(figure);
  if (snapshot) return snapshot;
  const diagram = figure.querySelector<SVGSVGElement>("svg.d-svg");
  if (diagram) return figureCopy(diagram);

  // HTML charts need their full layout, including any inline plots. Copy
  // only the selected variant and leave the controls on the live chart.
  const body = figureCopy(figure.querySelector<HTMLElement>(".fig-body")!);
  body.querySelectorAll(".fig-toolbar, [data-variant][hidden]").forEach((el) => el.remove());
  return body;
}
