// How trades get their IDs (#170, #171): `giveIds` gives one to each trade
// row typed without it, `separate` a new one to each row but the first of
// rows sharing an ID. Opened once per writer by `openWriter`, which keeps
// the lock and runs them under it. Moved out of write.ts as it was; what
// they closed over comes in through `openIds`' arguments.
import type { Clock } from "./request";
import type { Value } from "./sheets";
import type { openNames } from "./writeNames";
import {
  contentOf,
  landed,
  sharing,
  stillShows,
  underFormula,
} from "./writeRows";
import {
  cellName,
  ID_COLUMN,
  newId,
  quoted,
  type RawRow,
  takenIds,
} from "./writeRules";
import { grid, type openSheet, TRADES, width } from "./writeSheet";
import type { Given, Ided, Split } from "./writeTypes";

export function openIds(
  sheet: ReturnType<typeof openSheet>,
  fillIn: ReturnType<typeof openNames>["fillIn"],
  clock: Clock,
) {
  const { base, ask, cells, readTrades } = sheet;

  // `fillIds`' work, run under the lock (#170): each trade row of the block
  // holding something but no ID gets a new ID through `fillIn`, which writes
  // only ID cells a fresh read still finds blank, in one request. The trades
  // are then read again, and an ID counts as landed only on a row whose other
  // cells are those its row was read with: a sort or a hand edit in between is
  // reported, and nothing more is written for it. A row a formula elsewhere
  // fills gets none: whole, it reads as empty; its ID cell alone, or with the
  // cells around it, it is left out here.
  async function giveIds(sending: { written: boolean }): Promise<Ided> {
    // Rows are chosen, and checked after, as formulas: one read says both
    // what a row holds and whether its ID cell is a formula, which is the
    // person's even when it shows nothing. What IDs show is read apart, so a
    // new one repeats none and an ID a formula elsewhere fills is seen: a sort
    // between the two reads can at most leave a row for a later try.
    const got = await readTrades("FORMULA");
    if (got.state !== "read") return got;
    const { block, rows } = got;
    const size = width(block);
    const { endRowIndex: _, ...open } = grid(block);
    const [shown = []] = await cells([open]);
    const named = Math.min(
      rows.length,
      block.endRowIndex - block.startRowIndex,
    );
    const formulas = rows.slice(0, named).flatMap((row, index) => {
      const cell = row[ID_COLUMN];
      return typeof cell === "string" && cell.startsWith("=") ? [index] : [];
    });
    const content = (row: RawRow) => contentOf(row, size);
    const inUse = takenIds(shown);
    const under = underFormula(rows, shown);
    const made: Given[] = [];
    for (let index = 0; index < named; index++) {
      const row = rows[index] ?? [];
      // A formula's text is not blank: a formula ID cell gets nothing.
      if ((row[ID_COLUMN] ?? "") !== "") continue;
      // Empty as typed but showing something: a formula elsewhere fills it.
      if ((shown[index]?.[ID_COLUMN] ?? "") !== "" || under.has(index))
        continue;
      if (content(row).every((cell) => cell === "")) continue;
      const id = newId(inUse, clock.random);
      inUse.add(id.toUpperCase());
      made.push({ index, id });
    }
    if (made.length === 0) {
      return { state: "ided", given: [], taken: [], moved: [], formulas };
    }
    const filled = await fillIn(
      TRADES,
      made.map(({ index, id }) => ({
        row: index,
        column: ID_COLUMN,
        value: id,
      })),
      sending,
    );
    if (filled.state !== "filled") return filled;
    const left = new Set(filled.taken);
    const isLeft = ({ index }: Given) =>
      left.has(cellName(block, index, ID_COLUMN));
    // `fillIn`'s own read-back sees only the cells written: a row that moved
    // carries its ID elsewhere, so the trades are read whole.
    const [after = []] = await cells([open], "FORMULA");
    const meant = landed(rows, after, size);
    const sent = made.filter((given) => !isLeft(given));
    return {
      state: "ided",
      given: sent.filter(meant),
      taken: made.filter(isLeft).map(({ index }) => index),
      moved: sent.filter((given) => !meant(given)),
      formulas,
    };
  }

  // `splitIds`' work, run under the lock (#171): of rows sharing an ID, as a
  // copied row leaves, each but the first in row order gets a new ID. As #169
  // changes a row, a copy is written only if a fresh read still shows it, and
  // the row keeping the ID, as the app showed them (`shown`, the trades as the
  // read module gave them); only its ID cell goes, all in one request. The
  // trades are then read again, as `giveIds` does.
  async function separate(
    shown: readonly (readonly Value[])[],
    sending: { written: boolean },
  ): Promise<Split> {
    const got = await readTrades();
    if (got.state !== "read") return got;
    const { block, rows } = got;
    const size = width(block);
    const named = block.endRowIndex - block.startRowIndex;
    const { endRowIndex: _, ...open } = grid(block);
    // An ID cell holding a formula is the person's: never written. A sort
    // between the two reads shows as an ID cell that reads otherwise.
    const [typed = []] = await cells([open], "FORMULA");
    const plain = (index: number) =>
      (typed[index]?.[ID_COLUMN] ?? "") === (rows[index]?.[ID_COLUMN] ?? "");
    const still = (index: number) =>
      stillShows(rows[index] ?? [], shown[index] ?? [], size);
    const split = {
      given: [] as Given[],
      changed: [] as number[],
      moved: [] as Given[],
      outside: [] as number[],
      formulas: [] as number[],
      first: block.startRowIndex + 1,
    };
    const inUse = takenIds(rows);
    const made: Given[] = [];
    for (const [keep = 0, ...copies] of sharing(rows)) {
      for (const index of copies) {
        if (index >= named) split.outside.push(index);
        else if (!plain(index)) split.formulas.push(index);
        else if (!still(keep) || !still(index)) split.changed.push(index);
        else {
          const id = newId(inUse, clock.random);
          inUse.add(id.toUpperCase());
          made.push({ index, id });
        }
      }
    }
    if (made.length === 0) return { state: "split", ...split };
    sending.written = true;
    await ask(`${base}/values:batchUpdate`, {
      method: "POST",
      body: JSON.stringify({
        valueInputOption: "RAW",
        data: made.map(({ index, id }) => ({
          range: `${quoted(block.title)}!${cellName(block, index, ID_COLUMN)}`,
          majorDimension: "ROWS",
          values: [[id]],
        })),
      }),
    });
    const [after = []] = await cells([open]);
    const meant = landed(rows, after, size);
    return {
      state: "split",
      ...split,
      given: made.filter(meant),
      moved: made.filter((given) => !meant(given)),
    };
  }

  return { giveIds, separate };
}
