/**
 * The site can be served under a base path (`base` in astro.config.mjs, for
 * example /labs), so root-relative links must carry it. Write paths as if the
 * site were at the root and pass them through `withBase`.
 */
const BASE = import.meta.env.BASE_URL.replace(/\/$/, "");

/** With base /labs: `/blog` → `/labs/blog`. Leaves absolute URLs and fragments alone. */
export const withBase = (path: string) => (path.startsWith("/") && !path.startsWith("//") ? `${BASE}${path}` : path);

/** With base /labs: `/labs/blog` → `/blog`: a pathname as if the site were at the root. */
export const stripBase = (pathname: string) =>
  pathname === BASE ? "/" : pathname.startsWith(`${BASE}/`) ? pathname.slice(BASE.length) : pathname;
