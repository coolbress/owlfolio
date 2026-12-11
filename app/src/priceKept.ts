// A holding's price typed on Home and not saved, kept on this phone while the
// app leaves to sign in again from Home (#375), as the add-a-trade form's input
// is (draftKept.ts): until a signed-in opening on the same sheet takes it, a
// save of a price, or sign-out; and for one hour at most (#381, keptAge.ts).
import { keptAt, stillKept } from "./keptAge";

const KEY = "owlfolio.price";

// The code whose field it was, and the text as typed (`1,500` stays `1,500`).
export type PriceKept = { code: string; text: string };

// False when it could not be kept: leaving would then lose it.
export function keepPrice(sheet: string, typed: PriceKept): boolean {
  try {
    localStorage.setItem(KEY, JSON.stringify({ sheet, typed, at: keptAt() }));
    return true;
  } catch {
    return false;
  }
}

// The price kept for this sheet, given out once. Another sheet's stays, while
// it is within the hour; older is dropped. Storage blocked or holding
// something else reads as nothing kept.
export function takePrice(sheet: string): PriceKept | undefined {
  let kept: { sheet?: unknown; typed?: PriceKept; at?: unknown };
  try {
    kept = JSON.parse(localStorage.getItem(KEY) ?? "{}") ?? {};
  } catch {
    return undefined;
  }
  if (!stillKept(kept.at)) {
    dropPrice();
    return undefined;
  }
  if (kept.sheet !== sheet) return undefined;
  dropPrice();
  return kept.typed;
}

export function dropPrice(): void {
  try {
    localStorage.removeItem(KEY);
  } catch {
    // Blocked: nothing was kept.
  }
}
