// What the session keeps on this phone between openings: the made sheet's
// ID (#166) and the zones the person kept (#167), both forgotten at
// sign-out. Moved out of session.ts as it was.
import type { Kept } from "./zone";

// The made sheet's ID, kept on this phone until sign-out (#166). Decided
// 2026-12-08: forgotten then, so another account never opens it.
const KEPT = "owlfolio.sheet";

export function keptSheet(): string | undefined {
  try {
    return localStorage.getItem(KEPT) ?? undefined;
  } catch {
    return undefined;
  }
}

export function keepSheet(id: string | undefined) {
  try {
    if (id) localStorage.setItem(KEPT, id);
    else localStorage.removeItem(KEPT);
  } catch {
    // Storage is blocked: the ID lives as long as this opening.
  }
}

// The sheet and device zones the person kept, said of one sheet's ID (#167).
// Forgotten with the sheet's ID at sign-out.
const KEPT_ZONE = "owlfolio.zone";

export function keptZone(): Kept | undefined {
  try {
    return JSON.parse(localStorage.getItem(KEPT_ZONE) ?? "null") ?? undefined;
  } catch {
    return undefined;
  }
}

export function keepZone(pair: Kept | undefined) {
  try {
    if (pair) localStorage.setItem(KEPT_ZONE, JSON.stringify(pair));
    else localStorage.removeItem(KEPT_ZONE);
  } catch {
    // Storage is blocked: asked again at the next opening.
  }
}
