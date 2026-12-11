// How long input kept over a sign-in (draftKept.ts, priceKept.ts) is given
// back. Decided 2026-12-11 (#381): one hour from being kept; older is dropped,
// with no sentence, so a sign-in given up at Google does not come back weeks on.
const HOUR = 60 * 60 * 1000;

// The time stored with the input when it is kept.
export const keptAt = (): number => Date.now();

// Whether input kept at `at` is still given back. A time ahead of now means the
// clock was set back since: within the hour that is a correction, and what was
// just typed stays; further, its age cannot be told, so it is dropped, as is
// input kept with no time.
export function stillKept(at: unknown, now = Date.now()): boolean {
  return typeof at === "number" && Math.abs(now - at) <= HOUR;
}
