/**
 * The careers page: which Arize roles count as Labs roles, curated by hand.
 *
 * Greenhouse is the source of truth for each role's title, team, location and
 * whether it is still open; this file only picks the roles, orders them and
 * says why each one is a Labs role. A role's id is the number at the end of
 * its Greenhouse URL (job-boards.greenhouse.io/arizeai/jobs/<id>).
 *
 * A role that closes drops off the page at the next build, with a warning
 * naming its id: delete it here then.
 */
export const careers = {
  /** Arize's public Greenhouse job board: boards-api.greenhouse.io/v1/boards/<board>. */
  board: "arizeai",
  /** Every open Arize role, linked under the Labs roles. */
  allRolesUrl: "https://job-boards.greenhouse.io/arizeai",
  roles: [
    {
      id: 6296853004, // Head of Applied Research
      pitch:
        "Build and lead Arize Labs: set the research agenda across evals, harness engineering and continual learning, and turn what production agents get wrong into answers the whole field can use.",
    },
    {
      id: 5778086004, // Senior Open Source Design Engineer
      pitch:
        "Design and build Arize Phoenix in the open: interfaces for traces, evals and agent workflows that work as well for the agents using them as for the people.",
    },
  ],
} as const satisfies {
  board: string;
  allRolesUrl: string;
  roles: readonly { id: number; pitch: string }[];
};
