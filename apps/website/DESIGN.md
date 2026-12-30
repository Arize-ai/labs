# Design guidelines

How pages on the Arize Labs site are laid out, and the rules that keep them
consistent. Values live in [`src/styles/tokens.css`](./src/styles/tokens.css);
this document says which ones to use where. When code and this document
disagree, fix one of them in the same change.

## Principles

- **Centre the column, not the text.** Columns are centred in the page; text
  inside them is left-aligned, titles included. The one exception is the
  landing hero, which centres its lockup and lede over the art.
- **Two widths, no others.** Content sits in the 1084px content column or the
  720px reading column. Don't invent a third.
- **Tokens only.** Colours, type sizes, spacing and widths come from
  `tokens.css`. A literal pixel value in a component is a bug unless it is a
  breakpoint (CSS can't read custom properties in media queries).
- **One accent.** Signal orange (`--accent`) marks one thing at a time: a
  hover, a number, a rule. It is never a fill behind text.

## Page types

Every page is one of three types. Pick the type first; it decides the layout.

| Type | Width | Layout | Pages |
|---|---|---|---|
| Landing | Full bleed and content column | `BaseLayout` + `sections/*` | `/` |
| Index | Content column, 1084px | `PageLayout` | blog, tags, team, glossary, brand, 404 |
| Reading | Reading column, 720px, centred | `PostLayout`, or `PageLayout width="prose"` | posts, glossary terms, mission, credits |

A **reading page** is mostly running text. It looks like a blog post: the
title block and the body share one centred 720px column, both left-aligned.
New long-form pages (an about page, a policy) are reading pages: use
`<PageLayout width="prose">` and put the body in `<div class="prose">`.

An **index page** lists or shows things in grids (cards, artwork, people) and
needs the full content column.

## Title block

Every interior page and post opens with the same title block,
[`PageHeader`](./src/components/PageHeader.astro). Don't build a page title
by hand.

In order, top to bottom:

1. **Eyebrow** (optional, index pages only). A mono caps label naming what
   the page is a list of, such as `Tag` or `404`. Reading pages don't use
   one, and no page uses it to repeat its nav label.
2. **Title.** `h1`, `--text-h2`, weight 600, `--tracking-tight`, balanced
   wrapping. Left-aligned.
3. **Intro** (optional). One or two sentences, `--text-intro`, `--soft`. On
   index pages it is capped at 52ch; in the reading column it spans the
   column.
4. **Meta line** (optional, `meta` slot). One line of mono caps, `--dim`,
   items spaced by `--space-6` and wrapping on narrow screens. Posts show
   date (and "Updated" date), author, reading time, then the PDF download
   and the Share menu, in that order. The two chips sit together at the
   right end of the line, spaced by `--space-2`, and Share opens a menu of networks rather than a row of
   icons, so the line stays one line. Other pages leave it out unless they have the
   same kind of facts.
5. **Extras** (optional, default slot). Navigation that belongs to the
   header, such as the blog's tag list or a "← All posts" link.

Spacing is fixed by the component: `--space-9` above the title and
`--space-7` below the block (`--space-7` and `--space-6` under 720px).

**Posts with generated cover art** choose how they open with `header` in
frontmatter. Posts with a cover image or a video always keep the plain title
block in the reading column, with the image or video under it.

- `beside` (the default) opens like the post's social card, with
  [`PostHero`](./src/components/PostHero.astro): the same title block in
  the left of the content column, and the cover art printed large on the
  right. The art's dot ground runs the full width of the window, entering
  from the left edge, with a hard top edge against the nav, and fades out
  past the hero into the start of the body. The meta line sits under the
  intro, as in the plain title block, but in the reading column. As the
  page scrolls, the art, the title and the meta line fade away together
  (not with reduced motion). Under 840px the art becomes a full-width band
  above the title block.
- `below` keeps the plain title block in the reading column, and the art
  follows it as the post's first content, where a cover image would sit:
  the full content width, in the social card's 40:21 shape, framed by the
  card's corner ticks rather than a border.
- `text` is the plain title block alone. The post's card in lists and its
  social card still carry the art.

To compare the three on any post, run `astro dev` and open
`/dev/post-headers`.

**Outline.** A long post can open with an outline,
[`PostOutline`](./src/components/PostOutline.astro): set `outline: true` in
its frontmatter. Under the title block, between two rules, "In this post"
and the post's `##` headings as numbered links, without an Appendix or
References section. With `header: below`, the art sits beside the list
rather than above it, fading in with no frame; the list is as wide as its
longest line (up to a cap), and list and art are centred together in the
content column, never narrower than the reading column. With any other
header the post gets the list alone, in two columns; under 900px every post
gets the list alone, in one column.

## Long-form content (`.prose`)

Post bodies, the mission page and bios use `.prose`, styled in
[`global.css`](./src/styles/global.css). Write Markdown; don't restyle
elements inside a single post.

- **Headings.** `##` for sections, `###` for subsections. Don't bold a
  heading's text.
- **Body.** `--text-body-lg` (18px; 16px on phones), line height 1.65.
  Emphasis with `**bold**` and `_italic_` sparingly.
- **Tables.** Markdown tables span the reading column, with ruled rows and
  mono caps headers. Under 720px a wide table scrolls sideways inside itself;
  the page never scrolls sideways. Keep header labels short so they wrap
  cleanly.
- **Images.** Store them in `src/assets/` and render with `<Image>` from
  `astro:assets` with `widths` and `sizes`, so phones don't download desktop
  files. For the reading column: `widths={[720, 1440]}` and
  `sizes="(max-width: 720px) 100vw, 720px"`. Images get a 1px `--rule`
  border.
- **Captions.** Put the image in a `<figure>` with a `<figcaption>`. Captions
  are `--text-small`, `--soft`, `--space-2` below the figure.
- **Galleries.** Several images that belong together go in
  [`<Gallery items={[…]} />`](./src/components/lightbox/Gallery.astro), a
  grid of cropped thumbnails that browse as their own sequence full screen,
  each with its own caption.
- **Figures.** Diagrams and charts are Astro components built from the
  figure primitives (see [Figures](#figures)), not HTML pages in iframes.
  [`<Embed>`](./src/components/Embed.astro) is only for third-party pages we
  don't own.
- **Asides and summaries.** A TL;DR or a note goes in
  [`<Callout title="…">`](./src/components/Callout.astro) (MDX only).
- **Code.** Fenced blocks with a language, highlighted with the Pierre theme
  in both light and dark. Every block gets a Copy button in its top-right
  corner ([`CodeCopy`](./src/components/CodeCopy.astro)), shown on hover or
  focus, and always on touch screens.
- **Quotes.** `>` blockquotes: an accent rule on the left, `--soft` text.

## Citing a post

Every post ends with a citation block,
[`Citation`](./src/components/Citation.astro), above its tags. It's built
from the frontmatter by [`citation.ts`](./src/lib/citation.ts), so posts
don't add one. It has a mono caps label, the reference line in a quote
(`Family, Given. (Mon YYYY). Title. Arize Labs. URL.`), and the same
reference as a BibTeX entry in a code block with a Copy button, then a
"Download PDF" button ([`PdfLink`](./src/components/PdfLink.astro)).

Authors are listed by family name, taken as the last word of their `name`.
When that's wrong, for example with two family names, set `citeAs:
"Family, Given"` in the team entry.

The post's `<head>` also carries Google Scholar's `citation_*` tags (title,
authors as "Family, Given", dates, abstract, keywords and the PDF), which
Zotero and other reference managers read when a reader saves the page.

## Glossary

`/glossary` lists every term from A to Z: the term, its definition and its
category in one ruled row, under a bar of letters that stays below the site
header (on phones it's two rows and scrolls away).

Each term's page is a reading page. The definition is the intro, and the meta
line links back to the glossary and gives the category and the date the entry
was last checked, with the `PDF` button at its right end. After the body
come "See also" (related terms and posts), related research and references,
all from the frontmatter. Like a post, each term has a Markdown copy at its
URL plus `.md`, in `llms.txt` and `llms-full.txt`, and a PDF (see "Print and
PDF").

Explain the term in full, for an engineer new to it, in about 350 to 550
words with no headings: a plain-language opening, how it works, why it
matters (with numbers from the sources), then "**In practice:**" on what to
do, and any formal definition last ("**Formally,**"). Bold lead-ins stand in
for headings. Detail, not padding: cut any sentence the reader wouldn't miss. Cite claims inline as posts do ("[Guo et al., 2017](…)"), list only
cited works under `sources`, and suggest one or two more in `research`.
A term that is easier shown than told can use figures, as posts do, from
`src/components/figures/glossary/` (calibration has three). Open a term with a
plain-language sentence, as Wikipedia does, before any formal definition.
Write formulas in LaTeX with `<Tex tex="…" />` (`src/components/Tex.astro`;
add `block` for a display formula). They render to MathML at build time, and
the Markdown copy keeps the LaTeX.

## Print and PDF

Every post can be read on paper. The print stylesheet,
[`print.css`](./src/styles/print.css), sets a post like a preprint, and
[`post-pdf.mjs`](./src/integrations/post-pdf.mjs) prints it to a PDF with
Chrome at build time, at the post's URL plus `.pdf`. The `PDF` button in the
meta line and "Download PDF" under the citation link to it. Video posts have
no PDF. Glossary terms print the same way, at `/glossary/<term>.pdf`: the
title block has the term, its category and date, and the definition in the
abstract's place; the body prints unnumbered, with its references as a
bibliography.

On paper a post is:

1. **Masthead.** `Arize Labs` and the post's address in mono caps, over a
   rule. First page only.
2. **Title block**, centred ([`PaperFront`](./src/components/PaperFront.astro),
   which only print shows): the title, the authors, their affiliation in
   italics, the dates, then the **abstract** with the tags as keywords. The
   abstract is the post's `abstract` in frontmatter, or its `description`.
   Write an `abstract` for a post that reads as a paper: a paragraph that
   states the question, the method and the result.
3. **Body.** One justified column of Source Serif at 10.5pt, hyphenated.
   Sections are numbered, `1` for `##` and `1.1` for `###`, up to the
   first Appendix or References `##`. After it nothing is numbered, but
   an Appendix's `###`s are lettered `A`, `B`, `C`. The list under
   References is set with hanging indents. Name those sections exactly so.
   A post whose `##`s number themselves ("Step 1: …") prints no numbers of
   its own.
4. **Figures** keep their frame and sans type, at the column's width. The
   title moves under the frame as the caption's first line, `Figure 1:`
   (refer to figures in the text as "Figure 1", which reads on both). A
   figure never splits across pages unless it's taller than one. Animated
   figures print their finished state, charts fully grown. A figure with
   variants prints every one, each under its option's name ("Provider:
   Anthropic") in place of the control: one after another, or two to a row
   from four up. A hand-built figure that redraws one chart for each choice
   does the same with a print copy per choice: wrap the live chart and its
   control in `.fig-screen-only`, put the copies in `.fig-print-only`, and
   label each with a `.fig-variant-label` (the glossary's `AutoAccept` and
   `ReliabilityDiagram`).
5. **Tables** are set as booktabs: a rule above, under the header and
   below, with no rules between rows. **Code** wraps rather than scrolls.
6. **Cite this post**, without the PDF button.

Paper leaves out the nav, footer, hero and cover art, the outline, share
and copy buttons, the full screen viewer and embedded pages (an `<Embed>`
prints its address instead). Print is always the light theme on white.
Pages after the first carry `Arize Labs` and the title as a running head,
and every page its number.

Captions are read on paper too: say what to take away first, and keep
"Hover over…" to a last sentence.

To check a post, run `astro dev` and open `/blog/<post>.pdf`, which prints
it on request, or print the page from the browser. A build needs Google
Chrome or a Playwright Chromium (`PDF_BROWSER` names another binary);
without one it fails on CI and warns locally. `SITE_PDF=false` builds
without PDFs.

## Figures

Diagrams and charts in posts share one frame and one kit of primitives, in
[`src/components/figure/`](./src/components/figure/). Each figure is a
component in `src/components/figures/<post>/` that a post imports and drops
in with no props (`<ToolCallingLoop />`), so the figure's data and copy live
in one place.

**The frame.** [`<Figure>`](./src/components/figure/Figure.astro) gives every
figure the same parts, top to bottom:

1. **Header.** `Fig. 01` and the title in mono caps. Figures number
   themselves in the order they appear. On the right, a "View full screen"
   button (see [Full screen](#full-screen)), after the pause and replay
   buttons on animated figures.
2. **Frame.** `--fig-ground` with a `--rule` border. Diagrams sit on a dot
   ground (`ground="dots"`), fainter than the page margins' (`--fig-dot`);
   charts sit on a plain ground. Zones
   and ghost nodes are opaque, so the dots stop at their edges and never sit
   behind text. Only zones nested inside one another use `fill="tint"`, so
   they darken as they nest.
3. **Status line** (animated figures). What the figure is showing right now,
   with the step number in accent. HTML, so it stays readable when a diagram
   is scrolled on a phone.
4. **Caption.** What to take away, and how to interact (hover, focus, pick a
   variant).

**Widths.** Charts are `width="prose"` (the reading column). Diagrams are
`width="wide"`: they leave the reading column for the content column, 1084px,
which is drawn 1032 units across so one diagram unit is one pixel. Under
820px a diagram stops shrinking and scrolls sideways inside its frame, like a
table, rather than shrinking its text below about 10px.

**Height.** A figure fits on a laptop screen without scrolling: header, frame
and caption together stay under about 700px at 1440px wide. A chart that
runs taller gets tighter rows, one shared axis rather than one per panel, or
plots that are wider than they are tall.

**Encoding.** The same meaning gets the same mark in every figure:

| Mark | Means |
|---|---|
| Accent (solid, or a tint with an accent edge) | The thing the figure is about: the result that reaches the model, Jev's series, the verification path |
| Ink | The user's input, the active step |
| Dot texture | Bulk data: payloads, tokens, other series in a chart |
| Hatch | Overhead, or what it would have cost: tool definitions, the preamble without code mode |
| Tinted zone with corner ticks | A part of the system (the user, the agent loop, a server) |
| Dashed edge | A sandbox or container boundary |
| Solid wire, chevron head | Flow; a dashed wire hasn't happened yet |
| Fine dot texture on a segment | Tokens read from the prompt cache (strips, KV blocks) |
| Accent tint with an accent edge on a segment | Tokens processed at the full input price |
| Blocks moving along a wire | Something being sent: a hollow block is a call, an accent block the result, and a train of small shaded blocks a payload (a wider, longer train is a bigger payload) |

Still one accent at a time: don't add colours per series or per tool. If a
figure needs to tell more things apart, use texture, position and labels.

**Diagram primitives** (SVG, in `figure/diagram/`): `Diagram` (the canvas
and texture patterns), `Zone`, `Node`, `Wire`, `Chip`, `Code`, `Meter`,
`Strip` (a prompt or context window as a row of segments, laid out by
`strip.ts`), and `Legend` (HTML, under the diagram). Text inside diagrams uses the `d-*`
classes: `d-tag` (mono caps label), `d-title`, `d-sub`, `d-mono`, `d-code`.
Give anything a scene will change a `k` (it becomes `data-key`).

**Chart primitives** (HTML, in `figure/chart/`): `BarList`, `IntervalPlot`,
`ColumnChart`, and `VariantControl` to switch between `[data-variant]`
panels. They reflow at any width, take `tip` text for the hover and focus
tooltip, and grow in when they scroll into view.
A hand-built figure whose rows or cells take a tooltip gets its highlight from
the `fig-hover` class: it extends `--hover-bleed` (8px) past the element's
sides so text at the edges doesn't touch the ends of the highlight, without
moving anything.

**Motion.** An animated figure's markup is its finished state, which is what
readers see without JavaScript, with reduced motion, and when the animation
ends. A `<script>` in the figure registers a scene with
[`defineScene`](./src/components/figure/motion.ts): `setup` puts it in its
first frame and `play` is the timeline, written with the scene's helpers
(`state`, `show`, `reveal`, `sweep`, `caption`, `wait`, `grow`, `draw`,
`type`, `stream`, `fly`). Build a diagram up with `reveal`: pieces appear
whole, one after another in reading order, about a tenth of a second apart,
rather than sliding or fading in. `stream` sends blocks along a wire: they turn with it, grow out of
the box they leave, shrink into the box they reach and pass under the wire's
label. Keep motion deterministic, with no random jitter, so a replay looks the
same every time. Scenes play once, when the figure is half in view; time stops while
they're paused or scrolled away. Number the steps in `caption` so readers
know how far along they are.

Checklist for a new figure:

- [ ] A component in `src/components/figures/<post>/`, wrapped in `<Figure>`.
- [ ] `aria-label` on the diagram says what it shows, not what it looks like.
- [ ] Only the encodings above; tokens for every colour.
- [ ] Checked at 1440px and 390px, light and dark, with motion and with
      reduced motion.
- [ ] At 1440px wide, all of it is on screen at once, caption included.

## Full screen

Every image in prose, the post cover and every figure can open full screen
([`lightbox/`](./src/components/lightbox/)), loaded on every page by
`BaseLayout`. Nothing needs adding to a post: images get a "View full
screen" button in their top-right corner (on hover or focus, always on
touch screens, and clicking the image works too), and figures get one in
their header, next to the play buttons.

**The viewer.** The page, nearly covered, under the figures' dot ground; the
item in the middle at the largest size that fits, framed with a
`--rule` border; its caption under it in the reading column; and,
when there's more than one item, a counter (`03 / 12`), previous and next
buttons and a strip of thumbnails, the current one ruled in accent.
Images open at the largest file in their `srcset`, never past their own
size. Figures are moved into the viewer live and back on close, so
animations keep playing and tooltips and variant controls keep working.
A figure keeps its layout there and is scaled as a whole, up to 1.5 times,
so all of it is on screen without scrolling and nothing in it is squeezed;
the viewer tries a few widths and keeps the one that shows it largest, so a
figure can lay out differently with more room (a container query). Only a
figure that would have to shrink below 0.6 times, such as a long chart on a
phone, stays at the page's size and scrolls.

**Browsing.** Everything on a page is one sequence, in reading order.
Arrow keys, Page Up and Down, Home and End move through it, as do sideways
swipes on touch screens and trackpads. Esc, the close button or a click on
the ground closes it, and the page lands on the item last viewed. Focus
stays in the viewer while it's open and goes back to the item's button.
Opening and closing follow the figure frame when the layouts match. When
a chart reflows or a phone shows an overview of a wide diagram, the two
layouts crossfade. With reduced motion, all transitions use opacity alone.

**Previews.** The thumbnail strip shows diagrams in their finished state
and charts with the selected variant, scaled down from reading width.
Previews are inert so only the live figure responds to input.

**Primitives.** For anything the viewer doesn't pick up on its own:

| Use | For |
|---|---|
| `<Gallery items caption columns aspect width>` | A grid of images that browse as their own sequence |
| `<Expandable title group>` | Anything else, shown live: a wide table, an embed, a video |
| `data-lightbox` | Enrols an element (an `<img>`, or anything to show live) |
| `data-lightbox-group="name"` | On an item or an ancestor: browse only that group |
| `data-lightbox-caption="…"` | The caption, when the item has no `<figcaption>` |
| `data-lightbox-title="…"` | The item's name for screen readers and thumbnails |
| `data-lightbox-src="…"` | A larger file to show full screen (images) |
| `data-lightbox-off` | On an item or an ancestor: leave it out |
| `openLightbox(el)`, `openLightbox([{ src, alt, caption }], i)` | Open from a script, on an item or on images not on the page |

Images inside a link keep the link and aren't enrolled.

## Social cards

Every page has a 1200 × 630 social card, the image link previews show
(`og:image`, `twitter:image`). Cards are drawn at build time by
[`src/lib/og/`](./src/lib/og/) and served from `/og/`: `/og/site.png`,
`/og/blog/<post>.png`, `/og/team/<member>.jpg`. Don't make cards by hand
unless a post needs one (see below).

**Layout.** A card is a poster with one job: the title has to read at the
size a phone shows it, about half size. Every card has the same parts, so a
feed of our links reads as a series:

- **Text, left.** An eyebrow in mono caps at the top (`Blog · Nov 13,
  2026`, `Video · …`, `Team`), the lockup at the bottom, and between them the
  title in Urbanist 700, as large as fits (92px down to 56px), with one line
  under it: the byline and reading time, or a description. Nothing is under
  20px, and the domain is left to the preview, which prints it anyway.
- **Art, right.** The post's halftone cover art printed large, bleeding off
  the edge, its dot ground fading into the card so there is no box. Video
  posters and headshots run full bleed instead; a cover image is framed on
  the dot ground, uncropped up to 8:5, as covers are often screenshots.

Cards use the dark theme: paper type and halftone on ink is the boldest
thing the brand has, and it stands out in feeds, which are mostly light. One
accent, as on the site: the orange in the cover art, or the play button on a
video.

**Which card a page gets.** Posts and team members get their own card.
Pages listed in `PAGES` in [`cards.ts`](./src/lib/og/cards.ts) (blog, team,
mission, credits, brand) get theirs; add a new interior page there, with copy
matching its title block. Everything else (tag pages, 404) uses the site
card.

**Video posts.** Set `video` in a post's frontmatter: `src` (an MP4 under
`public/` or an https URL) or `youtube` (an id), plus `poster`, `duration`
in seconds and optionally `width`, `height` and `captions` (WebVTT). The video
replaces the cover at the top of the post. The card runs the poster full
bleed with a play button and the running time, and the eyebrow says `Video`. The page announces the video with
`og:video` (an MP4, or YouTube's embed player), which Slack, Discord and
Facebook play inline, and a `VideoObject` in the JSON-LD for search. X gets
the large image card rather than a player card: player cards need X's
approval and a hosted player page, and the card with the play button leads to
the post, where the video is.

**Custom cards.** A post can set `ogImage` to a hand-made 1200 × 630 image
in `src/assets/`, which replaces its generated card. Keep it under 300 KB
(WhatsApp drops larger previews), and keep the title and lockup inside the
centre 1000 × 630, as some apps crop the sides.

## Type

| Token | Size | Use |
|---|---|---|
| `--text-display` | 44 to 96px | Landing hero only |
| `--text-h2` | 36 to 56px | Page and post titles (`h1`), landing section headings |
| `--text-feature` | 32 to 48px | Landing feature rows (projects) |
| `--text-h3` | 22px | Prose `###`, post card titles, credit titles |
| `--text-h4` | 17px | Member names, compact post cards |
| `--text-intro` | 20px (18px on phones) | Title block intro |
| `--text-body-lg` | 18px | Prose |
| `--text-body` | 16px | UI text, prose on phones |
| `--text-small` | 14px | Captions, tables, card descriptions |
| `--text-micro` | 11px | Eyebrows, meta lines, table headers (mono caps) |

Urbanist (`--font-sans`) for everything people read; Geist Mono
(`--font-mono`) only in uppercase, tracked `--tracking-micro`, for labels
and metadata (the `.eyebrow` class).

## Colour

Use the semantic tokens, never the palette directly:

- `--fg` and `--bg` for text and page ground; `--surface` for frames that
  sit on the ground (embeds).
- `--soft` for secondary text (intros, captions); `--dim` for labels and
  metadata.
- `--rule` for every 1px line: table rows, image borders, section rules.
- `--accent` for the one highlighted thing.

Every token has a dark value. If something needs a colour that has no token,
add the token in both themes rather than hard-coding it.

## Spacing and breakpoints

The spacing scale runs from `--space-1` (4px) to `--space-9` (96px), plus
`--space-section` between landing sections. Use the scale; don't add
in-between values.

Breakpoints, as literals in media queries:

- **1100px:** gutters shrink and section spacing tightens.
- **840px:** side-by-side rows stack.
- **720px:** grids collapse, the nav collapses, prose drops to 16px and
  tables become scroll boxes.

## Checklist for a new page

- [ ] Picked the page type: index or reading.
- [ ] Used `PageLayout` (with `width="prose"` for reading) or `PostLayout`;
      no hand-built title.
- [ ] No eyebrow on a reading page, and no eyebrow repeating the nav label.
- [ ] Text left-aligned; only the column is centred.
- [ ] Only tokens for colour, type and spacing.
- [ ] Images through `<Image>` with `widths` and `sizes`.
- [ ] Checked at 1440px and 390px wide, in light and dark: no sideways
      scroll, and no table or figure wider than its column.
- [ ] An interior page: added to `PAGES` in `src/lib/og/cards.ts` so it gets
      its own social card.
