/**
 * A content loader for the curated Labs roles (`src/careers.config.ts`): it
 * fetches Arize's public Greenhouse job board once per build and keeps the
 * curated roles that are still open, in the curated order.
 *
 * The board API is public and needs no key:
 * https://developers.greenhouse.io/job-board.html
 */
import type { Loader } from "astro/loaders";
import { z } from "astro/zod";

export const jobSchema = z.object({
  title: z.string(),
  /** Greenhouse's location label, such as "Remote (United States)". */
  location: z.string(),
  /** The first department, such as "Engineering". */
  department: z.string().optional(),
  /** The Greenhouse job post, where candidates read the full description and apply. */
  url: z.url(),
  pitch: z.string(),
  /** Position in the curated list. */
  order: z.number(),
  firstPublished: z.coerce.date().optional(),
  updatedAt: z.coerce.date(),
});

/** The fields of a board job this loader reads. */
interface BoardJob {
  id: number;
  title: string;
  absolute_url: string;
  location?: { name?: string } | null;
  departments?: { name: string }[];
  first_published?: string | null;
  updated_at: string;
}

const TIMEOUT_MS = 15_000;

async function fetchBoard(board: string): Promise<BoardJob[]> {
  // `content=true` is what adds departments; the description it brings is unused.
  const url = `https://boards-api.greenhouse.io/v1/boards/${encodeURIComponent(board)}/jobs?content=true`;
  let lastError: unknown;
  for (let attempt = 0; attempt < 2; attempt++) {
    try {
      const res = await fetch(url, { signal: AbortSignal.timeout(TIMEOUT_MS) });
      if (!res.ok) throw new Error(`${url} answered ${res.status}`);
      const body = (await res.json()) as { jobs?: BoardJob[] };
      if (!Array.isArray(body.jobs)) throw new Error(`${url} returned no jobs list`);
      return body.jobs;
    } catch (error) {
      lastError = error;
    }
  }
  throw lastError;
}

export function greenhouseLoader(options: { board: string; roles: readonly { id: number; pitch: string }[] }): Loader {
  return {
    name: "greenhouse",
    async load({ store, logger, parseData }) {
      let jobs: BoardJob[];
      try {
        jobs = await fetchBoard(options.board);
      } catch (error) {
        // In dev, keep the roles from the last successful load rather than
        // stop the server. A build starts empty, so it fails here and the
        // live site stays on its last good deploy.
        if (store.keys().length > 0) {
          logger.warn(`Couldn't reach Greenhouse; keeping the roles from the last load. ${error}`);
          return;
        }
        throw new Error(`Couldn't load the careers page's roles from Greenhouse board "${options.board}": ${error}`);
      }

      const byId = new Map(jobs.map((job) => [job.id, job]));
      store.clear();
      for (const [order, role] of options.roles.entries()) {
        const job = byId.get(role.id);
        if (!job) {
          logger.warn(`Role ${role.id} is no longer on the Greenhouse board; remove it from src/careers.config.ts.`);
          continue;
        }
        const id = String(job.id);
        const data = await parseData({
          id,
          data: {
            title: job.title.trim(),
            location: job.location?.name?.trim() || "Remote",
            department: job.departments?.[0]?.name,
            url: job.absolute_url,
            pitch: role.pitch,
            order,
            firstPublished: job.first_published ?? undefined,
            updatedAt: job.updated_at,
          },
        });
        store.set({ id, data });
      }
    },
  };
}
