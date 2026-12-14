// Trades not yet confirmed in the sheet, kept on this phone until a check sees
// them there (#168, step 5), so closing the app loses none.
import type { Value } from "./sheets";

const KEY = "owlfolio.unsaved";

// Counts the sign-outs: a list opened before one writes nothing after it.
let forgotten = 0;

// Sign-out forgets every trade kept here (#459): they are a person's own. A
// list opened earlier, still held by a check or an "add it again" under way,
// no longer writes, or it would bring them back.
export function forgetUnsaved(): void {
  forgotten += 1;
  try {
    localStorage.removeItem(KEY);
  } catch {
    // Blocked: nothing was kept.
  }
}

export type Unsaved = {
  // This phone's name for the trade, before and after the sheet has its ID.
  key: string;
  // The ID of the sheet it is for.
  sheet: string;
  // The cells as the save screen gave them.
  cells: Value[];
  // The trade's ID, once a save answered with one.
  id?: string;
  // When it was kept, in ms since 1970: only a read asked later can tell
  // whether the sheet still holds it (#177).
  at?: number;
};

// Storage is read as it is found: an item not of this shape is dropped, so
// one bad item never stops the app opening.
const isUnsaved = (item: unknown): item is Unsaved => {
  const t = item as Partial<Unsaved> | null;
  return (
    typeof t === "object" &&
    t !== null &&
    typeof t.key === "string" &&
    typeof t.sheet === "string" &&
    Array.isArray(t.cells) &&
    (t.id === undefined || typeof t.id === "string") &&
    (t.at === undefined || typeof t.at === "number")
  );
};

type Store = {
  getItem: (key: string) => string | null;
  setItem: (key: string, value: string) => void;
};

// A browser set to block site data throws on any use of localStorage: the
// trades are then kept for this opening only.
export function openUnsaved(store: () => Store = () => localStorage) {
  let kept: Unsaved[] = [];
  const opened = forgotten;
  try {
    const read = JSON.parse(store().getItem(KEY) ?? "[]");
    if (Array.isArray(read)) kept = read.filter(isUnsaved);
  } catch {
    // Blocked, or not this app's list: no trades.
  }

  const put = (next: Unsaved[]) => {
    kept = next;
    if (opened !== forgotten) return;
    try {
      store().setItem(KEY, JSON.stringify(kept));
    } catch {
      // Blocked: kept in memory for this opening.
    }
  };

  return {
    // Kept before the save is sent, or once it answered saved (missing.ts,
    // #177); the answer is the trade's key.
    keep(sheet: string, cells: Value[], at?: number): string {
      const key = crypto.randomUUID();
      put([...kept, { key, sheet, cells, ...(at !== undefined && { at }) }]);
      return key;
    },
    mark(key: string, id: string) {
      put(kept.map((trade) => (trade.key === key ? { ...trade, id } : trade)));
    },
    // Only once a refresh after the save found the trade's ID: the delayed
    // check alone is not enough, since #157's experiment 7 saw a row lost
    // after its read-back. A trade with no ID was never saved: it is saved
    // anew, not checked.
    forget(key: string) {
      put(kept.filter((trade) => trade.key !== key));
    },
    list: (sheet: string) => kept.filter((trade) => trade.sheet === sheet),
  };
}
