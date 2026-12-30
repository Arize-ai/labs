// @ts-check
/**
 * A PDF of every post and glossary entry, for reading offline and citing:
 * the page printed by Chrome with the print stylesheet (src/styles/print.css),
 * which sets it like a preprint. It is served at the page's URL plus `.pdf`
 * (`/blog/a-post` → `/blog/a-post.pdf`) and linked from the page (PdfLink).
 *
 * - A page gets a PDF when its <head> names one in `citation_pdf_url`
 *   (PostLayout and the glossary's term page write it, with Google
 *   Scholar's other `citation_*` tags).
 *   The PDF's title, authors, abstract and keywords come from those tags.
 * - It's printed on US Letter with the page's own @page margins, with
 *   backgrounds (figures draw with them), as a tagged PDF with bookmarks
 *   for the headings. Reduced motion puts animated figures in their finished
 *   state, and every image is loaded first. Requests off the site are
 *   blocked, so a third-party script can't change or slow the print.
 *
 * After `astro build` the PDFs are files in the build: a static server
 * serves the build to the browser. Under `astro dev` a middleware prints
 * them on request from the dev server, so the links work there too.
 *
 * Chrome comes from `PDF_BROWSER` (a path to a Chrome or Chromium binary),
 * else the installed Google Chrome, else a Playwright Chromium. Without one
 * the build fails on CI (`CI` is set) and elsewhere warns and leaves the PDFs
 * out. `SITE_PDF=false` leaves them out on purpose, for a faster build.
 */
import { createRequire } from "node:module";
import { createServer } from "node:http";
import { readdir, readFile, stat, writeFile } from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";

import { PDFDict, PDFDocument, PDFHexString, PDFName, PDFString } from "pdf-lib";

/** @typedef {import("playwright-core").Browser} Browser */
/** @typedef {import("astro").AstroIntegrationLogger} Logger */

/** Pages printed at once in a build. */
const CONCURRENCY = 4;

const TYPES = /** @type {Record<string, string>} */ ({
  ".html": "text/html; charset=utf-8",
  ".css": "text/css; charset=utf-8",
  ".js": "text/javascript; charset=utf-8",
  ".mjs": "text/javascript; charset=utf-8",
  ".json": "application/json",
  ".svg": "image/svg+xml",
  ".png": "image/png",
  ".jpg": "image/jpeg",
  ".jpeg": "image/jpeg",
  ".webp": "image/webp",
  ".avif": "image/avif",
  ".gif": "image/gif",
  ".ico": "image/x-icon",
  ".woff2": "font/woff2",
  ".woff": "font/woff",
  ".mp4": "video/mp4",
  ".vtt": "text/vtt",
});

/** @type {Record<string, string>} */
const ENTITIES = { amp: "&", lt: "<", gt: ">", quot: '"', apos: "'" };

/** Undo the escaping in an HTML attribute value. @param {string} s */
const decode = (s) =>
  s.replace(/&(?:#(\d+)|#x([\da-f]+)|(amp|lt|gt|quot|apos));/gi, (match, dec, hex, name) =>
    dec ? String.fromCodePoint(Number(dec)) : hex ? String.fromCodePoint(parseInt(hex, 16)) : (ENTITIES[name.toLowerCase()] ?? match),
  );

/**
 * The values of a page's `<meta name=…>` tags, by name.
 * @param {string} html
 * @param {string} name
 */
function metaAll(html, name) {
  const re = new RegExp(`<meta\\s+name="${name}"\\s+content="([^"]*)"`, "g");
  return [...html.matchAll(re)].map((m) => decode(m[1]));
}

/**
 * What the PDF says about itself, from the page's tags.
 * @param {string} html
 */
export function pdfInfoOf(html) {
  const [pdfUrl] = metaAll(html, "citation_pdf_url");
  if (!pdfUrl) return undefined;
  const one = (/** @type {string} */ name) => metaAll(html, name)[0];
  const date = (/** @type {string | undefined} */ ymd) => (ymd ? new Date(`${ymd.replaceAll("/", "-")}T00:00:00Z`) : undefined);
  return {
    pdfUrl,
    title: one("citation_title"),
    author: one("author"),
    abstract: one("citation_abstract"),
    keywords: (one("citation_keywords") ?? "").split(";").map((k) => k.trim()).filter(Boolean),
    publisher: one("citation_journal_title"),
    language: one("citation_language"),
    published: date(one("citation_publication_date")),
    updated: date(one("citation_online_date")),
  };
}

/**
 * Chrome, from PDF_BROWSER, the installed Google Chrome or a Playwright
 * Chromium, whichever launches first.
 * @returns {Promise<Browser>}
 */
async function launchBrowser() {
  // Loaded on first use, with Node's require rather than import(): in dev,
  // Astro evaluates this file in Vite's module runner and closes the runner
  // once the config has loaded, so a later import() here would fail with
  // "Vite module runner has been closed".
  /** @type {typeof import("playwright-core")} */
  const { chromium } = createRequire(import.meta.url)("playwright-core");
  const env = process.env.PDF_BROWSER;
  /** @type {import("playwright-core").LaunchOptions[]} */
  const tries = [...(env ? [{ executablePath: env }] : []), { channel: "chrome" }, { channel: "chromium" }, {}];
  /** @type {unknown[]} */
  const errors = [];
  for (const options of tries) {
    try {
      return await chromium.launch({ headless: true, ...options });
    } catch (error) {
      errors.push(error);
    }
  }
  throw new Error(
    `No Chrome or Chromium to print PDFs with. Install Google Chrome, run \`pnpm exec playwright-core install chromium\`, or set PDF_BROWSER to a browser binary.\n${errors.map(String).join("\n")}`,
  );
}

/**
 * Print a page to PDF as the print stylesheet sets it. Also returns the
 * text of the page's headings, which the bookmarks are named after.
 * @param {Browser} browser
 * @param {string} url the page
 * @param {string} origin requests elsewhere are blocked
 * @param {string | undefined} site the site's public origin, which links to its other pages point at
 * @returns {Promise<{ pdf: Uint8Array, headings: string[] }>}
 */
async function printPage(browser, url, origin, site) {
  // Twice the pixels, so images print from the sharper file in their srcset.
  const context = await browser.newContext({ reducedMotion: "reduce", colorScheme: "light", viewport: { width: 1280, height: 900 }, deviceScaleFactor: 2 });
  try {
    const page = await context.newPage();
    await page.route("**/*", (route) => (new URL(route.request().url()).origin === origin ? route.continue() : route.abort()));
    await page.emulateMedia({ media: "print" });
    const response = await page.goto(url, { waitUntil: "load" });
    if (!response?.ok()) throw new Error(`${url} answered ${response?.status() ?? "nothing"}`);
    const headings = await page.evaluate(async (site) => {
      // The page is served from a local server, so a link to another of the
      // site's pages would leave the PDF pointing at it. Point it at the site
      // (links within the page stay, as the PDF's internal links).
      if (site) {
        for (const a of document.querySelectorAll("a[href]")) {
          const href = new URL(/** @type {HTMLAnchorElement} */ (a).href);
          if (href.origin !== location.origin || href.pathname === location.pathname) continue;
          /** @type {HTMLAnchorElement} */ (a).href = new URL(href.pathname + href.search + href.hash, site).href;
        }
      }
      // Lazy images below the fold haven't loaded; paper needs all of them.
      for (const img of document.images) img.loading = "eager";
      await Promise.all([...document.images].map((img) => img.decode().catch(() => {})));
      // The serif is used only in print, so ask for each face before printing.
      await Promise.all(
        ['400 10pt "Source Serif 4 Variable"', 'italic 400 10pt "Source Serif 4 Variable"', '600 10pt "Source Serif 4 Variable"', '500 10pt "Geist Mono Variable"'].map((f) =>
          document.fonts.load(f).catch(() => {}),
        ),
      );
      await document.fonts.ready;
      return Array.from(document.querySelectorAll('h1, h2, h3, h4, h5, h6, [role="heading"]'), (h) => (h.textContent ?? "").replace(/\s+/g, " ").trim());
    }, site);
    const pdf = await page.pdf({ format: "Letter", printBackground: true, tagged: true, outline: true });
    return { pdf, headings };
  } finally {
    await context.close();
  }
}

/** A heading's text with its spaces and hyphens taken out, to match it however it was broken into lines. @param {string} s */
const squeeze = (s) => s.replace(/[\s\u00ad\u2010\u2011-]+/g, "");

/**
 * Chrome names each bookmark after its heading's lines as set, so a heading
 * that wraps loses the space at the break ("decisionmodels") and one that's
 * hyphenated keeps the hyphen. Name them after the headings' text instead.
 * @param {PDFDocument} doc
 * @param {string[]} headings
 */
function nameBookmarks(doc, headings) {
  /** @type {Map<string, string>} */
  const byKey = new Map();
  for (const text of headings) if (!byKey.has(squeeze(text))) byKey.set(squeeze(text), text);
  /** @param {import("pdf-lib").PDFObject | undefined} ref */
  const dict = (ref) => {
    const obj = ref && doc.context.lookup(ref);
    return obj instanceof PDFDict ? obj : undefined;
  };
  /** @param {PDFDict | undefined} item */
  const walk = (item) => {
    for (; item; item = dict(item.get(PDFName.of("Next")))) {
      const title = item.get(PDFName.of("Title"));
      if (title instanceof PDFString || title instanceof PDFHexString) {
        const text = byKey.get(squeeze(title.decodeText()));
        if (text) item.set(PDFName.of("Title"), PDFHexString.fromText(text));
      }
      walk(dict(item.get(PDFName.of("First"))));
    }
  };
  walk(dict(dict(doc.catalog.get(PDFName.of("Outlines")))?.get(PDFName.of("First"))));
}

/**
 * Set the PDF's document properties from the page's tags, and its dates to
 * the post's, so a rebuild of an unchanged post says the same; and name its
 * bookmarks after the headings.
 * @param {{ pdf: Uint8Array, headings: string[] }} printed
 * @param {NonNullable<ReturnType<typeof pdfInfoOf>>} info
 */
async function withInfo({ pdf: bytes, headings }, info) {
  const doc = await PDFDocument.load(bytes, { updateMetadata: false });
  nameBookmarks(doc, headings);
  if (info.title) doc.setTitle(info.title, { showInWindowTitleBar: true });
  if (info.author) doc.setAuthor(info.author);
  if (info.abstract) doc.setSubject(info.abstract);
  if (info.keywords.length) doc.setKeywords(info.keywords);
  if (info.publisher) doc.setCreator(info.publisher);
  if (info.language) doc.setLanguage(info.language);
  if (info.published) doc.setCreationDate(info.published);
  if (info.updated) doc.setModificationDate(info.updated);
  return doc.save();
}

/**
 * Serve a build at its base path, for the browser to print from.
 * @param {string} root the build's directory
 * @param {string} base the base path, with a trailing slash
 * @returns {Promise<{ origin: string, close: () => Promise<void> }>}
 */
async function serveBuild(root, base) {
  /** @param {string} file */
  const isFile = (file) => stat(file).then((s) => s.isFile(), () => false);
  const server = createServer(async (req, res) => {
    const { pathname } = new URL(req.url ?? "/", "http://localhost");
    /** @type {string} */
    let decoded;
    try {
      decoded = decodeURIComponent(pathname);
    } catch {
      // A malformed escape: answer it rather than crash the build.
      res.writeHead(400).end();
      return;
    }
    const file = path.join(root, decoded.slice(base.length));
    if (!decoded.startsWith(base) || !file.startsWith(root)) {
      res.writeHead(404).end();
      return;
    }
    for (const candidate of [file, path.join(file, "index.html"), `${file}.html`]) {
      if (await isFile(candidate)) {
        res.writeHead(200, { "Content-Type": TYPES[path.extname(candidate).toLowerCase()] ?? "application/octet-stream" });
        res.end(await readFile(candidate));
        return;
      }
    }
    res.writeHead(404).end();
  });
  await new Promise((resolve) => server.listen(0, "127.0.0.1", () => resolve(undefined)));
  const address = /** @type {import("node:net").AddressInfo} */ (server.address());
  return {
    origin: `http://127.0.0.1:${address.port}`,
    close: () => new Promise((resolve) => server.close(() => resolve())),
  };
}

/**
 * Whether the dev server answers requests for `host`, as Vite's host check
 * decides: localhost, an IP address, the configured host or one of
 * `server.allowedHosts`. The PDF middleware runs ahead of that check, so it
 * checks for itself before it fetches and prints from the Host it was given.
 * @param {string | undefined} host the request's Host header
 * @param {{ allowedHosts: string[] | true, host?: string | boolean }} options the dev server's `server` config
 */
function devHostAllowed(host, options) {
  if (!host) return false;
  if (options.allowedHosts === true) return true;
  /** @type {string} */
  let hostname;
  try {
    hostname = new URL(`http://${host}`).hostname;
  } catch {
    return false;
  }
  if (hostname === "localhost" || hostname.endsWith(".localhost") || hostname.startsWith("[") || /^\d+(?:\.\d+){3}$/.test(hostname)) return true;
  if (typeof options.host === "string" && hostname === options.host) return true;
  return options.allowedHosts.some((a) => (a.startsWith(".") ? hostname === a.slice(1) || hostname.endsWith(a) : hostname === a));
}

/** @param {URL} dir */
async function htmlFiles(dir) {
  const root = fileURLToPath(dir);
  const entries = await readdir(root, { recursive: true, withFileTypes: true });
  return entries
    .filter((e) => e.isFile() && e.name.endsWith(".html"))
    .map((e) => path.relative(root, path.join(e.parentPath, e.name)).split(path.sep).join("/"));
}

/**
 * Run `task` on every item, `limit` at a time.
 * @template T
 * @param {T[]} items
 * @param {number} limit
 * @param {(item: T) => Promise<void>} task
 */
async function eachLimited(items, limit, task) {
  const queue = [...items];
  await Promise.all(Array.from({ length: Math.min(limit, queue.length) }, async () => {
    for (let item = queue.shift(); item !== undefined; item = queue.shift()) await task(item);
  }));
}

/** @returns {import("astro").AstroIntegration} */
export default function postPdf() {
  /** @type {string} */
  let base = "/";
  /** @type {string | undefined} */
  let site;
  const off = process.env.SITE_PDF === "false";
  return {
    name: "post-pdf",
    hooks: {
      "astro:config:done": ({ config }) => {
        base = config.base.endsWith("/") ? config.base : `${config.base}/`;
        site = config.site;
      },

      "astro:server:setup": ({ server, logger }) => {
        /** @type {Promise<Browser> | undefined} */
        let browser;
        server.httpServer?.on("close", () => void browser?.then((b) => b.close()).catch(() => {}));
        server.middlewares.use(async (req, res, next) => {
          // Astro strips the base path from `req.url`; `originalUrl` keeps it.
          const url = /** @type {{ originalUrl?: string }} */ (req).originalUrl ?? req.url;
          if (!url || !devHostAllowed(req.headers.host, server.config.server)) return next();
          const origin = `http://${req.headers.host}`;
          const { pathname } = new URL(url, origin);
          if (!pathname.startsWith(base) || !pathname.endsWith(".pdf")) return next();
          try {
            const pageUrl = new URL(pathname.slice(0, -".pdf".length), origin).href;
            const html = await fetch(pageUrl).then((r) => (r.ok ? r.text() : undefined));
            const info = html && pdfInfoOf(html);
            if (!info || new URL(info.pdfUrl).pathname !== pathname) return next();
            browser ??= launchBrowser();
            const pdf = await withInfo(await printPage(await browser, pageUrl, origin, site), info);
            res.setHeader("Content-Type", "application/pdf");
            res.end(Buffer.from(pdf));
          } catch (error) {
            // Launch again next time only if this browser failed to launch or
            // has gone; one that's still running is kept rather than leaked.
            const failed = browser;
            if (failed && !(await failed.then((b) => b.isConnected(), () => false)) && browser === failed) browser = undefined;
            logger.error(`Could not print ${pathname}: ${error}`);
            next(error);
          }
        });
      },

      "astro:build:done": async ({ dir, logger }) => {
        if (off) {
          logger.warn("SITE_PDF=false: no PDFs in this build, so the posts' PDF links lead nowhere");
          return;
        }
        /** @type {{ page: string, out: string, info: NonNullable<ReturnType<typeof pdfInfoOf>> }[]} */
        const jobs = [];
        for (const file of await htmlFiles(dir)) {
          const info = pdfInfoOf(await readFile(new URL(file, dir), "utf8"));
          if (!info) continue;
          const pdfPath = decodeURIComponent(new URL(info.pdfUrl).pathname);
          if (!pdfPath.startsWith(base)) throw new Error(`${file}: citation_pdf_url ${info.pdfUrl} is outside the site's base path ${base}`);
          jobs.push({ page: file.replace(/index\.html$/, ""), out: pdfPath.slice(base.length), info });
        }
        if (!jobs.length) return;

        /** @type {Browser} */
        let browser;
        try {
          browser = await launchBrowser();
        } catch (error) {
          if (process.env.CI) throw error;
          logger.warn(`${error instanceof Error ? error.message.split("\n")[0] : error} The build has no PDFs.`);
          return;
        }
        const started = Date.now();
        const server = await serveBuild(fileURLToPath(dir), base);
        try {
          await eachLimited(jobs, CONCURRENCY, async ({ page, out, info }) => {
            const pdf = await withInfo(await printPage(browser, `${server.origin}${base}${page}`, server.origin, site), info);
            await writeFile(new URL(out, dir), pdf);
          });
        } finally {
          await server.close();
          await browser.close();
        }
        logger.info(`Printed ${jobs.length} PDFs in ${((Date.now() - started) / 1000).toFixed(1)}s`);
      },
    },
  };
}
