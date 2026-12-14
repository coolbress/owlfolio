// Giving trades their IDs after a read (#170, #171): the IDs of the trades
// typed by hand, then the new IDs of the rows a copy left sharing one. Opened
// once per sheet by `openSession`, which calls `giveIds` and `splitIds` on
// each read that gave values. Moved out of session.ts as it was; what it
// closed over comes in through `openIdGiving`'s argument.
import type { SheetFile } from "./sessionTypes";
import type { Value } from "./sheets";
import { idOf, type Unsplit, withoutId } from "./trades";
import { sharedRows } from "./write";

type Trades = Value[][] | "missing" | undefined;

export function openIdGiving({
  writer,
  opening,
  signOuts,
  reread,
  redraw,
  giveFormulaIds,
  giveUnsplit,
}: {
  writer: ReturnType<NonNullable<SheetFile["write"]>>;
  // The count of sign-outs when the sheet was opened, and now: a write that
  // ends after a sign-out is told nothing.
  opening: number;
  signOuts: () => number;
  reread: () => void;
  redraw: () => void;
  giveFormulaIds: (ids: ReadonlySet<string>) => void;
  giveUnsplit: (rows: Unsplit[]) => void;
}) {
  let ids: "waiting" | "giving" | "done" = "waiting";
  // Trouble came after IDs were sent: they may have landed unseen.
  let sentUnseen = false;
  // The trades of the last read, for a split once the IDs are given.
  let lastTrades: Value[][] | "missing" | undefined;
  // The trades without an ID at the last try that a read still shows, such
  // as a formula's rows: not tried again until they change, so the
  // writer's lock stays free for a save.
  let tried: string[] = [];
  const giveIds = (trades: Trades) => {
    if (ids === "giving" || !writer.fillIds) return;
    const without = Array.isArray(trades) ? withoutId(trades) : [];
    tried = tried.filter((row) => without.includes(row));
    if (ids === "done" && tried.length === without.length) return;
    ids = "giving";
    void writer.fillIds().then((done) => {
      const given = done.state === "ided" || done.state === "other";
      ids = given ? "done" : "waiting";
      if (given) tried = without;
      if ("written" in done) sentUnseen = true;
      if (opening !== signOuts() || done.state !== "ided") return;
      const rows = Array.isArray(lastTrades) ? lastTrades : [];
      giveFormulaIds(
        new Set(
          done.formulas.flatMap((index) => idOf(rows[index] ?? []) ?? []),
        ),
      );
      // Written, on its row or off it: read, so the screens hold the IDs.
      if (sentUnseen || done.given.length + done.moved.length > 0) {
        sentUnseen = false;
        reread();
      } else splitIds?.(lastTrades);
    });
  };
  // "reread": the read after a split's write, which splits no more, so a
  // copy the sheet keeps sharing is tried on the next read, not at once.
  let splitting: "idle" | "splitting" | "reread" = "idle";
  // The shared rows a split left as they were (a copy changed since the
  // read, below the block, or with a formula ID): not tried again until
  // they change, so the writer's lock stays free for a save.
  let unsplit: string | undefined;
  const splitIds = (trades: Trades) => {
    lastTrades = trades;
    if (splitting === "reread") {
      splitting = "idle";
      return;
    }
    // Until the IDs are given, the read after them, or their end when
    // none was written, splits.
    const given = !writer.fillIds || ids === "done";
    if (splitting !== "idle" || !given || !writer.splitIds) return;
    const shared = Array.isArray(trades) ? sharedRows(trades) : undefined;
    if (!Array.isArray(trades) || !shared || shared === unsplit) return;
    splitting = "splitting";
    void writer.splitIds(trades).then((done) => {
      const split = done.state === "split";
      if (opening === signOuts() && split) {
        giveUnsplit(
          [...done.outside, ...done.formulas].map((index) => ({
            index,
            id: idOf(trades[index] ?? []) ?? "",
            row: done.first + index,
          })),
        );
        redraw();
      }
      const moved = split && done.given.length + done.moved.length > 0;
      // Trouble after the IDs were sent: they may have landed unseen.
      const wrote = moved || "written" in done;
      if (split && !moved) unsplit = shared;
      splitting = wrote ? "reread" : "idle";
      // Written: read, so the screens hold the new IDs and the sentence
      // goes.
      if (opening === signOuts() && wrote) reread();
    });
  };

  return { giveIds, splitIds };
}
