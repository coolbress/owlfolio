// Saved trades watched until the sheet is seen holding them (#168, step 5;
// #177), in every read asked after the save, which #168 relies on, and in a
// check a few seconds after each save, a best effort. One the sheet no longer
// holds is shown and asked about, never written again by
// itself, since the app cannot tell an overwrite from a hand delete. Only "add
// it again" writes it, as a new trade.
import type { Done } from "./saveTrade";
import type { Value } from "./sheets";
import type { openUnsaved } from "./unsaved";
import { type Checked, ID_COLUMN, missingIds, ORDER_COLUMN } from "./write";

// How long after a save a read holding the trade confirms it.
export const CONFIRM_MS = 60_000;
// How long after a save its check runs (#168, step 5): past the second #4
// measured for a written row's values, and short enough to be asked while
// the person still looks at the trade.
export const CHECK_MS = 5_000;

export type Missing = {
  key: string;
  // The trade's ID in the sheet, as it was saved.
  id: string;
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
  check,
  later = (run, ms) => void setTimeout(run, ms),
  changed,
  now = Date.now,
}: {
  sheet: string;
  kept: ReturnType<typeof openUnsaved>;
  save: (row: readonly Value[], earlier?: string) => Promise<Done>;
  // Which of these IDs the sheet no longer holds: write.ts' `check`.
  check: (ids: readonly string[]) => Promise<Checked>;
  // Runs `run` in `ms`: the check after a save.
  later?: (run: () => Promise<void>, ms: number) => void;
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
    // Its question goes too: "add it again" would write the old cells.
    deleted(id);
    kept.mark(kept.keep(sheet, [...cells], now()), id);
    later(delayed, CHECK_MS);
  }

  // A trade the person deleted (#180) is watched no more, its question gone:
  // the sheet no longer holds it because they asked.
  function deleted(id: string) {
    for (const t of kept.list(sheet)) {
      if (t.id?.toUpperCase() !== id.toUpperCase()) continue;
      kept.forget(t.key);
      shown.delete(t.key);
    }
  }

  // A trade edited (#179), `cells` its row: one still watched is watched with
  // these cells, so "add it again" would write them, its ID and Order left to
  // the write module. One confirmed before is not watched again.
  function edited(cells: readonly Value[], id: string) {
    const held = kept
      .list(sheet)
      .some((t) => t.id?.toUpperCase() === id.toUpperCase());
    if (!held) return;
    saved(cells.with(ID_COLUMN, null).with(ORDER_COLUMN, null), id);
  }

  // The check a few seconds after a save, of every trade watched. Trouble
  // tells nothing: the read at the next refresh is the check relied on.
  async function delayed() {
    const askedAt = now();
    // Only trades saved CHECK_MS ago or more: a later save waits for its own
    // check, and one left out is not judged, since the check's answer lacks
    // it and so holds it.
    const ids = kept
      .list(sheet)
      .flatMap((t) =>
        t.id && askedAt - (t.at ?? 0) >= CHECK_MS ? [t.id] : [],
      );
    if (ids.length === 0) return;
    const checked = await check(ids).catch(() => undefined);
    if (checked?.state !== "checked") return;
    const lacks = new Set(checked.missing.map((id) => id.toUpperCase()));
    judge((id) => !lacks.has(id.toUpperCase()), askedAt);
    changed();
  }

  // The trade rows of a read asked at `askedAt`: a trade saved before it is
  // missing when they lack its ID.
  function read(rows: unknown, askedAt: number | undefined) {
    if (!Array.isArray(rows) || askedAt === undefined) return;
    judge((id) => missingIds([id], rows).length === 0, askedAt);
  }

  // What a read or check asked at `askedAt` holds, by ID. Holding a trade
  // confirms it, so it is forgotten, only when asked a minute or more after
  // the save: #157's experiment 7 lost a row after its read-back had shown it,
  // so the read every save makes at once is too early to rely on. A read
  // asked before the save may not hold it yet, and tells nothing.
  function judge(holds: (id: string) => boolean, askedAt: number) {
    for (const t of kept.list(sheet)) {
      if (!t.id || (t.at ?? 0) >= askedAt) continue;
      if (!holds(t.id)) {
        if (!shown.has(t.key)) {
          shown.set(t.key, { key: t.key, id: t.id, cells: t.cells });
        }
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
      id: item.id,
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
    edited,
    deleted,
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
