// Saved trades watched until the sheet is seen holding them (#168, step 5;
// #177), in every read asked after the save: #168 relies on that check, the
// one a few seconds after a save being a best effort not built yet. One the
// sheet no longer holds is shown and asked about, never written again by
// itself, since the app cannot tell an overwrite from a hand delete. Only "add
// it again" writes it, as a new trade.
import type { Done } from "./saveTrade";
import type { Value } from "./sheets";
import type { openUnsaved } from "./unsaved";
import { missingIds } from "./write";

// How long after a save a read holding the trade confirms it.
export const CONFIRM_MS = 60_000;

export type Missing = {
  key: string;
  // The cells as they were saved.
  cells: Value[];
  // "Add it again" is under way.
  adding?: true;
  // How the last "add it again" went.
  done?: Done;
  // The ID a troubled "add it again" sent: its retry looks for it first.
  earlier?: string;
};

export function openMissing({
  sheet,
  kept,
  save,
  reread = () => {},
  changed,
  now = Date.now,
}: {
  sheet: string;
  kept: ReturnType<typeof openUnsaved>;
  save: (row: readonly Value[], earlier?: string) => Promise<Done>;
  // A trade added again is read, as every save is: asked once it is watched,
  // so that read can tell.
  reread?: () => void;
  // What is shown changed outside a read: draw again.
  changed: () => void;
  now?: () => number;
}) {
  const shown = new Map<string, Missing>();

  // A saved trade, watched from now; a trade saved again under its ID (the
  // form's change after the sheet's sentence) replaces the cells watched.
  function saved(cells: readonly Value[], id: string) {
    const same = (t: { id?: string }) =>
      t.id?.toUpperCase() === id.toUpperCase();
    for (const t of kept.list(sheet)) if (same(t)) kept.forget(t.key);
    kept.mark(kept.keep(sheet, [...cells], now()), id);
  }

  // The trade rows of a read asked at `askedAt`: a trade saved before it is
  // missing when they lack its ID. Holding it confirms it, so it is forgotten,
  // only on a read asked a minute or more after the save: #157's experiment 7
  // lost a row after its read-back had shown it, so the read every save makes
  // at once is too early to rely on. A read asked before the save may not hold
  // it yet, and tells nothing.
  function read(rows: unknown, askedAt: number | undefined) {
    if (!Array.isArray(rows) || askedAt === undefined) return;
    for (const t of kept.list(sheet)) {
      if (!t.id || (t.at ?? 0) >= askedAt) continue;
      if (missingIds([t.id], rows).length > 0) {
        if (!shown.has(t.key)) shown.set(t.key, { key: t.key, cells: t.cells });
      } else if (askedAt - (t.at ?? 0) >= CONFIRM_MS) {
        kept.forget(t.key);
        shown.delete(t.key);
      }
    }
  }

  // "Add it again": saved as a new trade. Its line stays, saying how it went.
  async function add(key: string) {
    const item = shown.get(key);
    if (!item || item.adding) return;
    const { done: _, ...asking } = item;
    shown.set(key, { ...asking, adding: true });
    changed();
    const done = await save(item.cells, item.earlier).catch(
      (): Done => ({ state: "again", why: "failed" }),
    );
    if (done.state === "saved") {
      kept.forget(key);
      saved(item.cells, done.id);
      reread();
    }
    if (!shown.has(key)) return;
    const earlier = (done.state === "again" && done.id) || item.earlier;
    shown.set(key, {
      key,
      cells: item.cells,
      done,
      ...(earlier && { earlier }),
    });
    changed();
  }

  // "Don't add": nothing written, and the trade forgotten.
  function drop(key: string) {
    kept.forget(key);
    shown.delete(key);
    changed();
  }

  return {
    saved,
    read,
    add,
    drop,
    list: () => [...shown.values()],
    // The screen changed: a trade added again is said no more.
    seen() {
      for (const [key, item] of shown) {
        if (item.done?.state === "saved") shown.delete(key);
      }
    },
  };
}
