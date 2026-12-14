// How a trade is changed or emptied (#169, #179, #180): found by its ID in a
// fresh read, written only if it still shows what the app showed, and read
// back. Opened once per writer by `openWriter`, which keeps the lock and
// runs `change` under it. Moved out of write.ts as it was; the requests it
// closed over come in through `openEdit`'s arguments.
import type { Value } from "./sheets";
import { byFormula, holding, shownRow, stillShows } from "./writeRows";
import {
  cellName,
  DAY_COLUMN,
  ID_COLUMN,
  letters,
  ORDER_COLUMN,
  quoted,
  type RawRow,
  rowAddress,
  sameId,
  sent,
} from "./writeRules";
import { type Grid, grid, type openSheet, width } from "./writeSheet";
import type { Edited } from "./writeTypes";

export function openEdit(
  sheet: ReturnType<typeof openSheet>,
  put: (address: string, row: readonly unknown[]) => Promise<void>,
  formatDay: (block: Grid, index: number, day: unknown) => Promise<void>,
) {
  const { base, ask, cells, readTrades } = sheet;

  // `edit`'s and `empty`'s work, run under the lock: throws a `Stop` on
  // trouble. `next` is "empty" to clear A:L, the ID and the Order too.
  async function change(
    id: string,
    shown: readonly Value[],
    next: readonly Value[] | "empty",
    sending: { written: boolean },
  ): Promise<Edited> {
    // The formulas are read first, so that the values compared are the last
    // read before the write.
    const got = await readTrades("FORMULA");
    if (got.state !== "read") return got;
    const { block } = got;
    const { endRowIndex: _, ...open } = grid(block);
    const [rows = []] = await cells([open]);
    const size = width(block);
    if (shown.length > size || (next !== "empty" && next.length !== size)) {
      throw new Error("an edit gives each of the block's cells");
    }
    const held = holding(rows, id, size);
    if (held.length === 0) return { state: "gone" };
    const matching = held.filter(({ index }) =>
      stillShows(rows[index] ?? [], shown, size, true),
    );
    if (matching.length === 0) return { state: "changed", rows: held };
    // The rows are read to the sheet's end; only the name's own are written.
    const named = block.endRowIndex - block.startRowIndex;
    const same = matching.filter(({ index }) => index < named);
    const [only] = same;
    if (!only) {
      return { state: "outside", indexes: matching.map(({ index }) => index) };
    }
    if (same.length > 1) {
      return { state: "shared", indexes: same.map(({ index }) => index) };
    }
    // An emptying takes no shared ID, though one row alone matches: should a
    // sort swap them before the write, the ID could not tell which was cleared.
    if (next === "empty" && held.length > 1) {
      return { state: "shared", indexes: held.map(({ index }) => index) };
    }
    const { index } = only;
    // The cells that change: all of an emptied row's. The ID and the hidden
    // Order are not the screen's to edit.
    const read = rows[index] ?? [];
    const changes =
      next === "empty"
        ? Array.from({ length: size }, (_, c) => ({ c, cell: "" }))
        : next.flatMap((cell, c) =>
            c === ID_COLUMN || c === ORDER_COLUMN || cell === (shown[c] ?? null)
              ? []
              : [{ c, cell: sent(cell) }],
          );
    // The row as its cells were typed, found by its ID, since a sort between
    // the two reads moves it. No typed ID: the ID cell holds a formula. With
    // another row showing the ID, only the same place will do, and only while
    // each cell typed there shows here: else it is the other row's.
    const typedId = (row: RawRow | undefined) => sameId(row?.[ID_COLUMN], id);
    const alone = held.length === 1;
    const typed = typedId(got.rows[index])
      ? got.rows[index]
      : alone
        ? got.rows.find(typedId)
        : undefined;
    if (!typed) return { state: "formula", columns: [ID_COLUMN] };
    const agrees = Array.from({ length: size }, (_, c) => c).every(
      (c) =>
        (typed[c] ?? "") === (read[c] ?? "") ||
        byFormula(typed[c] ?? "", read[c] ?? ""),
    );
    if (!alone && !agrees) return { state: "changed", rows: held };
    const columns = changes.flatMap(({ c }) =>
      byFormula(typed[c] ?? "", read[c] ?? "") ? [c] : [],
    );
    if (columns.length > 0) return { state: "formula", columns };
    const moved = {
      state: "moved",
      row: block.startRowIndex + index + 1,
      written: true,
    } as const;
    if (next === "empty") {
      // A clear cannot be conditional: a hand edit after the re-read goes too.
      sending.written = true;
      await put(rowAddress(block, index), Array<string>(size).fill(""));
      // The ID still there: a sort just before the write moved the trade, and
      // another row was cleared. Gone, the trade is emptied, and a row holding
      // an ID there now is another trade's.
      const [after = []] = await cells([open]);
      if (holding(after, id, size).length > 0) return moved;
      const back = after[index] ?? [];
      const another = (back[ID_COLUMN] ?? "") !== "";
      const left = another ? [] : back;
      const differs = left.flatMap((cell, c) =>
        (cell ?? "") === "" ? [] : [letters(block.startColumnIndex + c)],
      );
      return { state: "edited", index, row: shownRow(left, size), differs };
    }
    if (changes.length === 0) {
      return { state: "edited", index, row: shownRow(read, size), differs: [] };
    }
    await formatDay(
      block,
      index,
      changes.find(({ c }) => c === DAY_COLUMN)?.cell,
    );
    sending.written = true;
    await ask(`${base}/values:batchUpdate`, {
      method: "POST",
      body: JSON.stringify({
        valueInputOption: "RAW",
        data: changes.map(({ c, cell }) => ({
          range: `${quoted(block.title)}!${cellName(block, index, c)}`,
          majorDimension: "ROWS",
          values: [[cell]],
        })),
      }),
    });
    // Read back whole: a sort after the write took the trade to another row,
    // and one just before it put the cells on another trade's. Only the cells
    // sent are compared, since a formula left in place may follow them.
    const [after = []] = await cells([open]);
    const differing = (row: RawRow = []) =>
      changes.filter(({ c, cell }) => (row[c] ?? "") !== cell);
    const now = typedId(after[index])
      ? index
      : after.findIndex((row) => typedId(row) && differing(row).length === 0);
    if (now < 0 || differing(after[now]).length > 0) return moved;
    const found = shownRow(after[now] ?? [], size);
    return { state: "edited", index: now, row: found, differs: [] };
  }

  return { change };
}
