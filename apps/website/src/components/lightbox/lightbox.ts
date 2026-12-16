import { figureCopy, figurePreview } from "../figure/preview";
import { icon } from "./icons";

/**
 * Full screen viewer for the images and figures on a page.
 *
 * What it enrols on its own:
 *
 * - Every image in long-form content (`.prose img`) and the post cover,
 *   except images inside a link (they keep their link) or under
 *   `[data-lightbox-off]`.
 * - Every figure (`.fig`). Its "View full screen" button lives in the figure
 *   header (Figure.astro); the script reveals it.
 *
 * Anything else opts in with attributes, no script needed:
 *
 *   <img data-lightbox ...>                         an image
 *   <div data-lightbox data-lightbox-title="…">     any element, shown live
 *   data-lightbox-group="name"                      on the item or an ancestor: its own sequence
 *   data-lightbox-caption="…"                       caption text (else the item's figcaption)
 *   data-lightbox-src="…"                           a larger file to show full screen (images)
 *   data-lightbox-off                               on the item or an ancestor: don't enrol
 *
 * Items in the same group form one sequence in document order; without a
 * group, everything on the page is one sequence. Images are shown as a new
 * <img> at the largest size that fits, upgraded to the biggest srcset
 * candidate. Figures and other elements are moved into the viewer live (and
 * back on close), so animations, tooltips and controls keep working; a
 * placeholder holds their place and their figure number.
 *
 * Keys: ← → step, Home / End jump, Esc closes. Touch: swipe sideways.
 * Trackpad: swipe sideways. Focus is trapped in the viewer and returns to
 * the item's button on close.
 *
 * From script: openLightbox(element) or openLightbox([{ src, alt, caption }], 0).
 */

export interface ImageSpec {
  src: string;
  srcset?: string;
  alt?: string;
  caption?: string;
  width?: number;
  height?: number;
}

interface Item {
  kind: "image" | "live";
  /** The element on the page this item comes from (absent for script-only images). */
  source?: HTMLElement;
  /** The button that opens it, where focus returns on close. */
  button?: HTMLElement;
  image?: ImageSpec;
  title: string;
  caption: () => Node[];
  /** Figure number, for figures: kept while the figure is out of the page. */
  figNum?: number;
}

interface Slide {
  item: Item;
  el: HTMLElement;
  /** The image or moved element: what the open and close animations move. */
  content: HTMLElement;
  /** Live items: puts the element back, and the placeholder holding its place. */
  restore?: () => void;
  ph?: HTMLElement;
  /** Live items: the width it has on the page. */
  natural?: number;
  /** The stage can notify us again after the synchronous initial fit. */
  fitted?: { w: number; h: number };
}

const DEFAULT_GROUP = "page";
const EASE = "cubic-bezier(0.2, 0.8, 0.2, 1)";
const OPEN_MS = 300;
const CLOSE_MS = 220;
const STEP_MS = 240;
const SWIPE_PX = 64;
const SWIPE_VELOCITY = 0.35;

const reduced = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;
const pad2 = (n: number) => String(n).padStart(2, "0");

/** Move a node without tearing it down (keeps video playing, iframes loaded) where supported. */
function move(node: Node, parent: Node, before: Node | null = null) {
  const p = parent as ParentNode & { moveBefore?: (n: Node, c: Node | null) => void };
  if (typeof p.moveBefore === "function" && node.isConnected && (parent as Node).isConnected) {
    try {
      p.moveBefore(node, before);
      return;
    } catch {
      /* fall through: not movable atomically */
    }
  }
  parent.insertBefore(node, before);
}


/* ---- Items ------------------------------------------------------------ */

const groupOf = (el: HTMLElement) => el.closest<HTMLElement>("[data-lightbox-group]")?.dataset.lightboxGroup || DEFAULT_GROUP;

/** The "View full screen" button enrol() put in the item's box. */
const buttonOf = (el: HTMLElement) => el.closest(".lb-frame")?.querySelector<HTMLElement>(":scope > .lb-expand") ?? undefined;

function captionOf(el: HTMLElement, own?: HTMLElement | null): () => Node[] {
  return () => {
    const text = el.dataset.lightboxCaption;
    if (text) return [document.createTextNode(text)];
    return own ? Array.from(own.childNodes, (n) => n.cloneNode(true)) : [];
  };
}

function figNumber(fig: HTMLElement) {
  const scope = fig.closest(".prose") ?? document;
  return Array.from(scope.querySelectorAll(".fig")).indexOf(fig) + 1;
}

function itemFor(el: HTMLElement): Item {
  if (el instanceof HTMLImageElement) {
    const figure = el.closest("figure");
    // Both sides from the attributes or both from the file, never one of each,
    // so the image keeps its shape.
    const aw = Number(el.getAttribute("width"));
    const ah = Number(el.getAttribute("height"));
    const [width, height] = aw && ah ? [aw, ah] : [el.naturalWidth, el.naturalHeight];
    return {
      kind: "image",
      source: el,
      button: buttonOf(el),
      image: {
        src: el.dataset.lightboxSrc || el.currentSrc || el.src,
        srcset: el.dataset.lightboxSrc ? undefined : el.srcset || undefined,
        alt: el.alt,
        width: width || undefined,
        height: height || undefined,
      },
      title: el.dataset.lightboxTitle || el.alt || "Image",
      caption: captionOf(el, figure?.querySelector<HTMLElement>(":scope > figcaption")),
    };
  }
  if (el.classList.contains("fig")) {
    const n = figNumber(el);
    const name = el.querySelector(".fig-title")?.textContent?.trim() ?? "";
    return {
      kind: "live",
      source: el,
      button: el.querySelector<HTMLElement>("[data-fig-expand]") ?? undefined,
      title: `Fig. ${pad2(n)}${name ? `: ${name}` : ""}`,
      caption: captionOf(el, el.querySelector<HTMLElement>(":scope > figcaption")),
      figNum: n,
    };
  }
  return {
    kind: "live",
    source: el,
    button: buttonOf(el),
    title: el.dataset.lightboxTitle || el.getAttribute("aria-label") || "Item",
    caption: captionOf(el, el.querySelector<HTMLElement>(":scope > figcaption")),
  };
}

/** Every enrolled item in el's group, in document order. */
function sequenceFor(el: HTMLElement) {
  const group = groupOf(el);
  const els = Array.from(document.querySelectorAll<HTMLElement>("[data-lb-ready]")).filter((e) => groupOf(e) === group);
  return { items: els.map(itemFor), index: Math.max(0, els.indexOf(el)) };
}

/* ---- Enrolment -------------------------------------------------------- */

function expandButton(label: string) {
  const b = document.createElement("button");
  b.type = "button";
  b.className = "lb-expand";
  b.setAttribute("aria-label", label);
  b.title = label;
  b.innerHTML = icon("expand");
  return b;
}

/** Items whose button can't go inside them. */
const BOXED = "img, picture, video, audio, iframe, canvas, embed, object, svg, table";

function enroll(el: HTMLElement) {
  if (el.dataset.lbReady !== undefined || el.closest(".lb, [data-lightbox-off]")) return;
  // Images keep their link, and images inside a figure or another item go with it.
  if (el instanceof HTMLImageElement && el.closest("a, .fig, [data-lightbox]:not(img)")) return;

  if (el.classList.contains("fig")) {
    const btn = el.querySelector<HTMLButtonElement>("[data-fig-expand]");
    if (!btn) return;
    el.dataset.lbReady = "";
    btn.hidden = false;
    btn.addEventListener("click", () => openLightbox(el));
    return;
  }

  el.dataset.lbReady = "";
  const isImage = el instanceof HTMLImageElement;
  // The button needs a positioned box around the item to sit in its corner.
  // Images, media and tables can't hold it (their children aren't drawn, or
  // break the table), so they get a box of their own; an image in a <picture>
  // is boxed with its <picture>, so it keeps its sources.
  let frame = el;
  if (el.matches(BOXED)) {
    const box = isImage && el.parentElement instanceof HTMLPictureElement ? el.parentElement : el;
    frame = document.createElement("span");
    frame.className = isImage ? "lb-frame lb-frame-img" : "lb-frame";
    box.replaceWith(frame);
    frame.append(box);
  } else {
    el.classList.add("lb-frame");
  }
  if (isImage) el.addEventListener("click", () => openLightbox(el));
  const title = el.dataset.lightboxTitle || (isImage ? (el as HTMLImageElement).alt : "");
  const button = expandButton(title ? `View full screen: ${title}` : "View full screen");
  button.addEventListener("click", () => openLightbox(el));
  frame.append(button);
}

/** Enrol everything under root. Safe to call again after adding content. */
export function initLightbox(root: ParentNode = document) {
  root
    .querySelectorAll<HTMLElement>(".prose img, .cover img, img[data-lightbox], .fig, [data-lightbox]")
    .forEach(enroll);
}

/* ---- Viewer ----------------------------------------------------------- */

/** Live items in the viewer: how many widths to try, and how far they scale. */
const LIVE_WIDTHS = 6;
const LIVE_SCALE_MIN = 0.6;
const LIVE_SCALE_MAX = 1.5;

class Viewer {
  dialog!: HTMLDialogElement;
  stage!: HTMLElement;
  veil!: HTMLElement;
  chrome!: HTMLElement[];
  count!: HTMLElement;
  cap!: HTMLElement;
  capInner!: HTMLElement;
  thumbs!: HTMLElement;
  prev!: HTMLButtonElement;
  next!: HTMLButtonElement;
  announcer!: HTMLElement;

  items: Item[] = [];
  index = 0;
  current: Slide | null = null;
  /** The slide on its way out, and its animations; finished early by settle(). */
  leaving: { slide: Slide; anims: Animation[] } | null = null;
  /** Closing: input is ignored until the viewer is gone. */
  busy = false;
  isOpen = false;
  /** The open animation, finished early if the reader acts before it ends. */
  opening: Animation[] | null = null;

  private built = false;
  private fitFrame = 0;

  build() {
    if (this.built) return;
    this.built = true;
    const d = document.createElement("dialog");
    d.className = "lb";
    d.tabIndex = -1;
    d.innerHTML = `
      <div class="lb-veil" aria-hidden="true"></div>
      <div class="lb-top lb-chrome">
        <p class="lb-count" aria-hidden="true"></p>
        <p class="lb-hint" aria-hidden="true"><span class="lb-hint-browse"><kbd>←</kbd><kbd>→</kbd>Browse</span><span><kbd>Esc</kbd>Close</span></p>
        <button type="button" class="lb-btn lb-close" aria-label="Close" title="Close (Esc)">${icon("close")}</button>
      </div>
      <button type="button" class="lb-btn lb-prev lb-chrome" aria-label="Previous" title="Previous (←)">${icon("prev")}</button>
      <div class="lb-stage"></div>
      <button type="button" class="lb-btn lb-next lb-chrome" aria-label="Next" title="Next (→)">${icon("next")}</button>
      <div class="lb-cap lb-chrome"><div class="lb-cap-inner"></div></div>
      <div class="lb-thumbs lb-chrome" role="group" aria-label="All items"></div>
      <p class="visually-hidden" role="status"></p>`;
    document.body.append(d);

    this.dialog = d;
    this.veil = d.querySelector(".lb-veil")!;
    this.stage = d.querySelector(".lb-stage")!;
    this.chrome = Array.from(d.querySelectorAll<HTMLElement>(".lb-chrome"));
    this.count = d.querySelector(".lb-count")!;
    this.cap = d.querySelector(".lb-cap")!;
    this.capInner = d.querySelector(".lb-cap-inner")!;
    this.thumbs = d.querySelector(".lb-thumbs")!;
    this.prev = d.querySelector(".lb-prev")!;
    this.next = d.querySelector(".lb-next")!;
    this.announcer = d.querySelector('[role="status"]')!;

    d.querySelector(".lb-close")!.addEventListener("click", () => this.close());
    this.prev.addEventListener("click", () => this.step(-1));
    this.next.addEventListener("click", () => this.step(1));
    d.addEventListener("cancel", (e) => {
      e.preventDefault();
      void this.close();
    });
    d.addEventListener("keydown", (e) => this.onKey(e));
    d.addEventListener("wheel", (e) => this.onWheel(e), { passive: false });
    d.addEventListener("click", (e) => {
      // A click on the empty ground around the item closes, as on a backdrop.
      if (this.swiped) return void (this.swiped = false);
      const t = e.target as HTMLElement;
      if (t === d || t.matches(".lb-veil, .lb-stage, .lb-slide, .lb-top, .lb-cap, .lb-thumbs")) void this.close();
    });
    this.wireSwipe();
    // Variant controls update their panels before the event bubbles here.
    const refreshPreview = (e: Event) => {
      if (!this.current?.item.figNum || !(e.target as Element).closest("[data-variant-control]")) return;
      const preview = this.thumbs.querySelector(".lb-thumb[aria-current] > .fig-body");
      if (!preview) return;
      preview.replaceWith(figurePreview(this.current.content));
      this.fitPreviews();
    };
    this.stage.addEventListener("change", refreshPreview);
    this.stage.addEventListener("click", (e) => {
      if ((e.target as Element).closest("button[data-v]")) refreshPreview(e);
    });
    new ResizeObserver(() => this.fitPreviews()).observe(this.thumbs);
    new ResizeObserver(() => {
      cancelAnimationFrame(this.fitFrame);
      this.fitFrame = requestAnimationFrame(() => this.current && this.fit(this.current));
    }).observe(this.stage);
    window.visualViewport?.addEventListener("resize", () => {
      d.toggleAttribute("data-zoomed", (window.visualViewport?.scale ?? 1) > 1.01);
    });
  }

  /* -- Open and close -- */

  open(items: Item[], index: number) {
    if (this.isOpen || this.busy || !items.length) return;
    this.build();
    this.items = items;
    this.index = index;
    this.isOpen = true;

    const item = items[index];
    document.documentElement.dataset.lbOpen = "";
    this.dialog.showModal();
    this.dialog.toggleAttribute("data-single", items.length < 2);
    this.renderThumbs();
    // The caption and thumbnails determine the height left for the slide.
    this.sync(true);
    const slide = this.mount(item);
    this.current = slide;
    this.dialog.focus({ preventScroll: true });

    const anims = this.transition(slide, "in");
    this.opening = anims;
    Promise.all(anims.map((a) => a.finished.catch(() => {}))).then(() => {
      if (this.opening === anims) this.opening = null;
    });
  }

  private finishOpening() {
    const anims = this.opening;
    this.opening = null;
    anims?.forEach((a) => a.finish());
  }

  async close() {
    if (!this.isOpen || this.busy) return;
    this.busy = true;
    const slide = this.current!;
    this.current = null;
    const item = slide.item;

    // Restore the live figure first, so the page underneath the fading
    // viewer is already in its final layout, including any variant change.
    if (item.figNum) {
      const copy = figureCopy(slide.content);
      slide.el.append(copy);
      slide.restore!();
      slide.restore = undefined;
      slide.ph = undefined;
      slide.content = copy;
    }
    const target = slide.ph ?? item.source;
    if (target) {
      const r = target.getBoundingClientRect();
      if (r.bottom < 0 || r.top > innerHeight) target.scrollIntoView({ block: "center", behavior: "instant" });
    }

    // Esc during entry should retrace just the distance already travelled.
    const anims = this.opening ?? this.transition(slide, "out");
    if (this.opening) anims.forEach((a) => a.reverse());
    await Promise.all(anims.map((a) => a.finished.catch(() => {})));

    this.settle();
    this.unmount(slide);
    this.dialog.close();
    this.thumbs.replaceChildren();
    anims.forEach((a) => a.cancel());
    delete document.documentElement.dataset.lbOpen;
    this.isOpen = false;
    this.busy = false;
    (item.button ?? item.source)?.focus({ preventScroll: true });
  }

  /** Animate the unzoomed stage in viewport pixels. Matching the frames
   * excludes the changing header, controls and caption from the zoom. */
  private transition(slide: Slide, dir: "in" | "out") {
    const opening = dir === "in";
    const fadeOnly = reduced();
    const duration = fadeOnly ? 140 : opening ? OPEN_MS : CLOSE_MS;
    const options: KeyframeAnimationOptions = {
      duration,
      direction: opening ? "normal" : "reverse",
      fill: opening ? "backwards" : "forwards",
      easing: opening ? EASE : "ease-in-out",
    };
    const page = slide.ph ?? slide.item.source;
    const frame = (el: HTMLElement) => (el.querySelector(":scope > .fig-frame") ?? el).getBoundingClientRect();
    const rect = page && frame(page);
    const here = frame(slide.content);
    const away: Keyframe = { opacity: 0 };
    const home: Keyframe = { opacity: 1 };
    if (!fadeOnly && rect?.width && here.width && !this.leaving) {
      const scale = rect.width / here.width;
      // Reflowed charts and phone overviews have different proportions.
      // Crossfade those layouts instead of stretching one into the other.
      if (here.height <= this.stage.clientHeight && Math.abs(here.height * scale - rect.height) < rect.height * 0.05) {
        const stage = this.stage.getBoundingClientRect();
        const dx = rect.left - here.left;
        const dy = rect.top - here.top;
        away.transformOrigin = home.transformOrigin = `${here.left - stage.left}px ${here.top - stage.top}px`;
        away.transform = `translate(${dx}px, ${dy}px) scale(${scale})`;
        home.transform = "none";
        away.opacity = 1;
      } else {
        away.transform = "scale(0.975)";
        home.transform = "none";
      }
    }
    return [
      this.veil.animate([{ opacity: 0 }, { opacity: 1 }], options),
      ...this.chrome.map((el) => el.animate([{ opacity: 0, offset: 0 }, {}], options)),
      this.stage.animate([away, home], options),
    ];
  }

  /* -- Slides -- */

  private mount(item: Item): Slide {
    const el = document.createElement("div");
    el.className = "lb-slide";
    el.dataset.kind = item.kind;
    this.stage.append(el);

    if (item.kind === "image") {
      const spec = item.image!;
      const media = document.createElement("div");
      media.className = "lb-media";
      const img = document.createElement("img");
      img.alt = spec.alt ?? "";
      img.decoding = "async";
      img.src = spec.src;
      if (spec.width && spec.height) {
        img.width = spec.width;
        img.height = spec.height;
      }
      media.append(img);
      el.append(media);
      // Show the file the page already has at once, then swap in the largest one.
      if (spec.srcset) {
        const hi = new Image();
        hi.sizes = "100vw";
        hi.srcset = spec.srcset;
        hi.src = spec.src;
        hi.decode().then(() => (img.src = hi.currentSrc || hi.src), () => {});
      }
      img.addEventListener("load", () => {
        // The attributes give the page's size; the file shown can be bigger
        // (data-lightbox-src), and is only capped at its own size.
        if (!spec.srcset && img.naturalWidth > (spec.width ?? 0)) {
          spec.width = img.naturalWidth;
          spec.height = img.naturalHeight;
        }
        if (this.current?.content === media) this.fit(this.current);
      });
      item.source?.setAttribute("data-lb-active", "");
      const slide: Slide = { item, el, content: media };
      this.fit(slide);
      return slide;
    }

    // Live: move the element in, leaving a placeholder that keeps its size, place and figure number.
    const src = item.source!;
    const r = src.getBoundingClientRect();
    // Keep the inline figure visible while the veil fades in, including
    // the caption and the portion scrolled into view on a narrow screen.
    const ph = item.figNum ? figureCopy(src) : document.createElement("div");
    const body = item.figNum ? src.querySelector(".fig-body") : null;
    const scrollLeft = body?.scrollLeft ?? 0;
    if (!item.figNum) {
      const cs = getComputedStyle(src);
      ph.style.cssText = `width:${r.width}px;height:${r.height}px;margin:${cs.marginTop} ${cs.marginRight} ${cs.marginBottom} ${cs.marginLeft}`;
    }
    const style = src.getAttribute("style");
    src.before(ph);
    move(src, el);
    if (scrollLeft) ph.querySelector(".fig-body")!.scrollLeft = scrollLeft;
    if (item.figNum) src.style.counterReset = `fig ${item.figNum - 1}`;
    src.classList.add("lb-live");

    const slide: Slide = {
      item,
      el,
      content: src,
      ph,
      natural: r.width,
      restore: () => {
        src.classList.add("lb-fitting");
        src.classList.remove("lb-live");
        if (style === null) src.removeAttribute("style");
        else src.setAttribute("style", style);
        move(src, ph.parentNode!, ph);
        ph.remove();
        if (body) body.scrollLeft = scrollLeft;
        src.classList.remove("lb-fitting");
      },
    };
    this.fit(slide);
    return slide;
  }

  private unmount(slide: Slide) {
    if (slide.el.contains(document.activeElement) && this.isOpen) this.dialog.focus({ preventScroll: true });
    slide.item.source?.removeAttribute("data-lb-active");
    slide.restore?.();
    slide.el.remove();
  }

  /** Size the slide's content to the largest that fits the stage. */
  private fit(slide: Slide) {
    const cs = getComputedStyle(slide.el);
    const w = slide.el.clientWidth - parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight);
    const h = slide.el.clientHeight - parseFloat(cs.paddingTop) - parseFloat(cs.paddingBottom);
    if (w <= 0 || h <= 0) return;
    if (slide.item.kind === "live") {
      if (slide.fitted?.w === w && slide.fitted.h === h) return;
      slide.fitted = { w, h };
    }

    if (slide.item.kind === "image") {
      const media = slide.content;
      const img = media.querySelector("img")!;
      const iw = slide.item.image!.width || img.naturalWidth;
      const ih = slide.item.image!.height || img.naturalHeight;
      if (!iw || !ih) return;
      // The frame's border is outside the image, so leave room for it.
      const bw = media.offsetWidth - media.clientWidth;
      const bh = media.offsetHeight - media.clientHeight;
      // Never past the file's own size, so screenshots stay crisp.
      const s = Math.min((w - bw) / iw, (h - bh) / ih, 1);
      img.style.width = `${Math.floor(iw * s)}px`;
      img.style.height = `${Math.floor(ih * s)}px`;
      return;
    }

    // Live content keeps its own layout and is scaled as a whole, so nothing
    // in it is squeezed and all of it is on screen. Height grows with width
    // for diagrams (SVG) and barely for charts (HTML), and a figure can lay
    // out differently when it's wider, so try a few widths, from the one it
    // has on the page up to the stage (the content column for prose-width
    // figures), and keep the one that shows it largest.
    const el = slide.content;
    const capRaw = el.dataset.width === "prose" ? getComputedStyle(document.documentElement).getPropertyValue("--content-max") : "";
    const natural = Math.min(slide.natural || w, w);
    // A layout wider than the stage is fine when it's scaled down to fit.
    const widest = Math.max(natural, parseFloat(capRaw) || w);
    // With reduced motion, global.css gives every element a near-instant transition, and a layout
    // that is still in transition measures as the old one. Switch them off while trying widths.
    el.classList.add("lb-fitting");
    el.style.zoom = "";
    let best = { width: natural, scale: 1, score: 0 };
    for (let k = 0; k < LIVE_WIDTHS; k++) {
      const width = Math.round(natural + ((widest - natural) * k) / (LIVE_WIDTHS - 1));
      el.style.width = `${width}px`;
      const height = el.offsetHeight;
      // A pixel short of the stage, so rounding never leaves a scrollbar.
      const scale = Math.floor(Math.min(w / width, (h - 1) / height, LIVE_SCALE_MAX) * 1000) / 1000;
      // Its area on screen, weighted by scale so that larger type wins over a
      // wider layout of the same size.
      const score = width * height * scale ** 3;
      if (scale >= LIVE_SCALE_MIN && score > best.score * 1.01) best = { width, scale, score };
      if (widest === natural) break;
    }
    // Too tall to read at any width (a long chart on a phone): keep it at the
    // page's size and let the slide scroll.
    el.style.width = `${best.width}px`;
    if (Math.abs(best.scale - 1) > 0.01) el.style.zoom = String(best.scale);
    void el.offsetHeight;
    el.classList.remove("lb-fitting");
  }

  /* -- Navigation -- */

  step(by: number, fromX = 0) {
    this.go(this.index + by, fromX);
  }

  go(i: number, fromX = 0) {
    if (!this.isOpen || this.busy) return;
    if (i < 0 || i >= this.items.length) return this.bounce(i < 0 ? -1 : 1, fromX);
    if (i === this.index) return;
    this.finishOpening();
    this.settle();
    const dir = i > this.index ? 1 : -1;
    const out = this.current!;
    // Hold the outgoing slide still if the next caption changes height.
    out.el.style.height = `${out.el.offsetHeight}px`;
    this.index = i;
    this.sync();
    const inn = this.mount(this.items[i]);
    this.current = inn;

    const shift = reduced() ? 0 : Math.min(this.stage.clientWidth * 0.12, 96);
    const opts: KeyframeAnimationOptions = { duration: reduced() ? 140 : STEP_MS, easing: EASE, fill: "forwards" };
    const anims = [
      out.el.animate([{ transform: `translateX(${fromX}px)`, opacity: 1 }, { transform: `translateX(${fromX - dir * shift}px)`, opacity: 0 }], opts),
      inn.el.animate([{ transform: `translateX(${dir * shift + fromX * 0.3}px)`, opacity: 0 }, { transform: "none", opacity: 1 }], opts),
    ];
    out.el.style.pointerEvents = "none";
    this.leaving = { slide: out, anims };
    anims[0].finished.then(() => this.leaving?.slide === out && this.settle(), () => {});
    anims[1].finished.then(() => anims[1].cancel(), () => {});
  }

  /** Finish a step in progress now: put the outgoing item back. */
  private settle() {
    if (!this.leaving) return;
    const { slide, anims } = this.leaving;
    this.leaving = null;
    anims.forEach((a) => a.cancel());
    this.unmount(slide);
  }

  private bounce(dir: number, fromX: number) {
    if (!this.current || reduced()) return;
    this.current.el.animate(
      [{ transform: `translateX(${fromX}px)` }, { transform: `translateX(${-dir * 14 + fromX * 0.2}px)` }, { transform: "none" }],
      { duration: 320, easing: EASE },
    );
  }

  /** Update the counter, buttons, caption, thumbnails and announcement for the current item. */
  private sync(opening = false) {
    const n = this.items.length;
    const item = this.items[this.index];
    this.count.innerHTML = `<b>${pad2(this.index + 1)}</b> / ${pad2(n)}`;
    this.prev.disabled = this.index === 0;
    this.next.disabled = this.index === n - 1;
    const caption = item.caption();
    this.capInner.replaceChildren(...caption);
    this.cap.toggleAttribute("data-empty", caption.length === 0);
    this.dialog.setAttribute("aria-label", item.title);
    this.announcer.textContent = n > 1 ? `${this.index + 1} of ${n}: ${item.title}` : item.title;

    this.thumbs.querySelectorAll<HTMLElement>(".lb-thumb").forEach((t, i) => {
      if (i === this.index) {
        t.setAttribute("aria-current", "true");
        const left = t.offsetLeft - (this.thumbs.clientWidth - t.offsetWidth) / 2;
        this.thumbs.scrollTo({ left, behavior: opening || reduced() ? "instant" : "smooth" });
      } else t.removeAttribute("aria-current");
    });
  }

  private renderThumbs() {
    this.thumbs.replaceChildren(
      ...(this.items.length < 2 ? [] : this.items.map((item, i) => this.thumb(item, i))),
    );
    this.fitPreviews();
  }

  /** Lay out charts at reading width, then scale the whole chart to fit. */
  private fitPreviews() {
    const charts = this.thumbs.querySelectorAll<HTMLElement>(".lb-thumb > .fig-body");
    const sizes = Array.from(charts, (chart) => {
      const box = chart.parentElement!;
      return Math.min(box.clientWidth / chart.offsetWidth, box.clientHeight / chart.offsetHeight);
    });
    charts.forEach((chart, i) => (chart.style.transform = `scale(${sizes[i]})`));
  }

  private thumb(item: Item, i: number) {
    const b = document.createElement("button");
    b.type = "button";
    b.className = "lb-thumb";
    b.setAttribute("aria-label", `${i + 1}: ${item.title}`);
    b.title = item.title;
    b.addEventListener("click", () => this.go(i));

    if (item.kind === "image") {
      const img = document.createElement("img");
      img.alt = "";
      // Lazy before src, or it loads at once; and the srcset, so an image the
      // page hasn't loaded yet comes in at thumbnail size, not full size.
      img.loading = "lazy";
      const own = (item.source as HTMLImageElement | undefined)?.currentSrc;
      if (!own && item.image!.srcset) {
        img.sizes = "72px";
        img.srcset = item.image!.srcset;
      }
      img.src = own || item.image!.src;
      b.append(img);
      return b;
    }
    if (item.figNum) {
      b.append(figurePreview(item.source!));
      const tag = document.createElement("span");
      tag.className = "lb-thumb-num";
      tag.textContent = pad2(item.figNum);
      b.append(tag);
    }
    return b;
  }

  /* -- Input -- */

  private onKey(e: KeyboardEvent) {
    if (e.altKey || e.ctrlKey || e.metaKey) return;
    const t = e.target as HTMLElement;
    if (t.closest("input, select, textarea, [contenteditable], [role='slider']")) return;
    const to = { ArrowLeft: this.index - 1, ArrowRight: this.index + 1, PageUp: this.index - 1, PageDown: this.index + 1, Home: 0, End: this.items.length - 1 }[e.key];
    if (to === undefined) return;
    e.preventDefault();
    this.go(to);
  }

  private wheelX = 0;
  private wheelLocked = false;
  private wheelTimer = 0;

  /** Sideways trackpad swipes step through the sequence, once per gesture. */
  private onWheel(e: WheelEvent) {
    if (Math.abs(e.deltaX) <= Math.abs(e.deltaY) || scrollsSideways(e.target as Element, this.stage)) return;
    e.preventDefault();
    clearTimeout(this.wheelTimer);
    this.wheelTimer = window.setTimeout(() => {
      this.wheelLocked = false;
      this.wheelX = 0;
    }, 180);
    if (this.wheelLocked) return;
    this.wheelX += e.deltaX;
    if (Math.abs(this.wheelX) > 60) {
      this.wheelLocked = true;
      this.step(Math.sign(this.wheelX));
    }
  }

  private swiped = false;

  /** Touch: the item follows the finger sideways; let go past a threshold (or flick) to step. */
  private wireSwipe() {
    let id: number | null = null;
    let x0 = 0, y0 = 0, dx = 0, t0 = 0, lastX = 0, lastT = 0, v = 0;
    let mode: "idle" | "pending" | "drag" = "idle";
    const reset = () => {
      id = null;
      mode = "idle";
    };

    this.stage.addEventListener("pointerdown", (e) => {
      if (e.pointerType === "mouse" || this.busy || this.dialog.hasAttribute("data-zoomed")) return;
      if (id !== null) {
        // A second finger: a pinch, not a swipe.
        if (mode === "drag") this.snapBack(dx);
        return reset();
      }
      if (scrollsSideways(e.target as Element, this.stage)) return;
      id = e.pointerId;
      x0 = lastX = e.clientX;
      y0 = e.clientY;
      t0 = lastT = e.timeStamp;
      dx = v = 0;
      mode = "pending";
    });
    this.stage.addEventListener("pointermove", (e) => {
      if (e.pointerId !== id || !this.current) return;
      dx = e.clientX - x0;
      const dy = e.clientY - y0;
      if (mode === "pending") {
        if (Math.abs(dx) < 10 && Math.abs(dy) < 10) return;
        if (Math.abs(dx) < Math.abs(dy) * 1.2) return reset();
        mode = "drag";
        this.finishOpening();
        this.settle();
        this.stage.setPointerCapture(e.pointerId);
      }
      const dt = e.timeStamp - lastT;
      if (dt > 0) v = 0.8 * ((e.clientX - lastX) / dt) + 0.2 * v;
      lastX = e.clientX;
      lastT = e.timeStamp;
      const atEnd = (dx > 0 && this.index === 0) || (dx < 0 && this.index === this.items.length - 1);
      this.current.el.style.transform = `translateX(${atEnd ? dx / 3 : dx}px)`;
    });
    const end = (e: PointerEvent) => {
      if (e.pointerId !== id) return;
      const wasDrag = mode === "drag";
      reset();
      if (!wasDrag || !this.current) return;
      this.swiped = true;
      setTimeout(() => (this.swiped = false), 50);
      const el = this.current.el;
      const x = parseFloat(el.style.transform.replace(/[^-\d.]/g, "")) || 0;
      el.style.transform = "";
      const flick = Math.abs(v) > SWIPE_VELOCITY && e.timeStamp - t0 < 500;
      if (e.type === "pointerup" && (Math.abs(dx) > SWIPE_PX || flick)) this.step(dx < 0 ? 1 : -1, x);
      else this.snapBack(x);
    };
    this.stage.addEventListener("pointerup", end);
    this.stage.addEventListener("pointercancel", end);
  }

  private snapBack(x: number) {
    if (!this.current) return;
    this.current.el.style.transform = "";
    if (reduced()) return;
    this.current.el.animate([{ transform: `translateX(${x}px)` }, { transform: "none" }], { duration: 260, easing: EASE });
  }
}

/** Whether a gesture on el belongs to something inside the viewer that scrolls sideways (code, a wide table). */
function scrollsSideways(el: Element | null, stop: Element) {
  for (let e = el; e && e !== stop; e = e.parentElement) {
    if (e.scrollWidth > e.clientWidth + 1 && /(auto|scroll)/.test(getComputedStyle(e).overflowX)) return true;
  }
  return false;
}

let viewer: Viewer | null = null;

/**
 * Open the viewer on an enrolled element (its group becomes the sequence), or
 * on a list of images that aren't on the page.
 */
export function openLightbox(target: HTMLElement | ImageSpec[], index = 0) {
  viewer ??= new Viewer();
  if (Array.isArray(target)) {
    const items: Item[] = target.map((spec) => ({
      kind: "image",
      // A copy: the viewer fills in sizes once the file loads.
      image: { ...spec },
      title: spec.alt || "Image",
      caption: () => (spec.caption ? [document.createTextNode(spec.caption)] : []),
    }));
    viewer.open(items, Math.min(Math.max(0, index), items.length - 1));
    return;
  }
  if (target.dataset.lbReady === undefined) enroll(target);
  // Something that can't be enrolled (in a link, under data-lightbox-off)
  // opens on its own, rather than as whatever comes first in its group.
  if (target.dataset.lbReady === undefined) return viewer.open([itemFor(target)], 0);
  const { items, index: at } = sequenceFor(target);
  viewer.open(items, at);
}

export function closeLightbox() {
  return viewer?.close();
}
