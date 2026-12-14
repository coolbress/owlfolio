// How a name the app writes is written (#170, #176): `update` changes one
// row of it, `fill` fills the cells a fresh read finds blank. Opened once
// per writer by `openWriter`, which keeps the lock and runs them under it.
// Moved out of write.ts as it was; the requests they closed over come in
// through `openNames`' arguments.
import contract from "../contract.json" with { type: "json" };
import type { Value } from "./sheets";
import { shownRow, stillShows } from "./writeRows";
import { cellName, quoted, rowAddress, sent } from "./writeRules";
import { type openSheet, TRADES, width } from "./writeSheet";
import type { Blank, Edited, Filled } from "./writeTypes";

// Who may write a name: the contract's word for the app (`read` or `write`).
export const NAMES: Record<string, { app: string } | undefined> =
  contract.names;

export function openNames(
  sheet: ReturnType<typeof openSheet>,
  put: (address: string, row: readonly unknown[]) => Promise<void>,
) {
  const { base, ask, cells, locate, fresh, rowAt } = sheet;

  // A name the contract gives the app to write, and where it is; throws for
  // any other name.
  async function writable(name: string) {
    if (NAMES[name]?.app !== "write") {
      throw new Error("only a name the contract gives the app is written");
    }
    const { version, trades: range, title } = await locate(name);
    if (!version) return { state: "other", app: contract.version } as const;
    if (!range || title === undefined) return { state: "failed" } as const;
    return { state: "located", version, range, title } as const;
  }

  // `update`'s work, run under the lock: throws a `Stop` on trouble.
  async function rewrite(
    name: string,
    index: number,
    shown: readonly Value[],
    next: readonly Value[],
    sending: { written: boolean },
  ): Promise<Edited> {
    // A sort moves the trades: they are found by ID (`edit`), never by row.
    // Only `fillIds` writes a trade's cell by row, its ID, and checks after.
    if (name === TRADES) throw new Error("a trade is changed by its ID");
    const got = await writable(name);
    if (got.state !== "located") return got;
    const { version, range, title } = got;
    const size = width(range);
    const height = range.endRowIndex - range.startRowIndex;
    if (index < 0 || index >= height || !Number.isInteger(index)) {
      throw new Error("a row outside its name is never written");
    }
    if (shown.length > size || next.length !== size) {
      throw new Error("an update gives each of the name's columns");
    }
    const rows = await fresh(version, range);
    if (!Array.isArray(rows)) return rows;
    const read = rows[index] ?? [];
    if (!stillShows(read, shown, size)) {
      return {
        state: "changed",
        rows: [{ index, cells: shownRow(read, size) }],
      };
    }
    const row = next.map(sent);
    sending.written = true;
    await put(rowAddress({ ...range, title }, index), row);
    const back = await rowAt(range, index);
    const differs = row.flatMap((cell, c) =>
      (back[c] ?? "") === cell ? [] : [cellName(range, index, c)],
    );
    return { state: "edited", index, row: shownRow(back, size), differs };
  }

  // Cells of any name the app writes, each sent only if a fresh read finds it
  // blank, all in one request, then read back. #4's gap holds here too: a
  // value typed between the fresh read and the write is overwritten, and when
  // it equals the one sent, not even the read-back tells.
  async function fillIn(
    name: string,
    blanks: readonly Blank[],
    sending: { written: boolean },
  ): Promise<Filled> {
    const got = await writable(name);
    if (got.state !== "located") return got;
    const { version, range, title } = got;
    const height = range.endRowIndex - range.startRowIndex;
    for (const { row, column } of blanks) {
      if (row < 0 || row >= height || column < 0 || column >= width(range)) {
        throw new Error("a cell outside its name is never written");
      }
    }
    // Read as formulas: a formula showing nothing is the person's cell, and
    // is never written over (#170).
    const rows = await fresh(version, range, "FORMULA");
    if (!Array.isArray(rows)) return rows;
    const named = ({ row, column }: Blank) => cellName(range, row, column);
    const blank = ({ row, column }: Blank) =>
      (rows[row]?.[column] ?? "") === "";
    const open = blanks.filter(blank);
    const taken = blanks.filter((cell) => !blank(cell)).map(named);
    if (open.length === 0) return { state: "filled", taken, differs: [] };
    sending.written = true;
    await ask(`${base}/values:batchUpdate`, {
      method: "POST",
      body: JSON.stringify({
        valueInputOption: "RAW",
        data: open.map((cell) => ({
          range: `${quoted(title)}!${named(cell)}`,
          majorDimension: "ROWS",
          values: [[sent(cell.value)]],
        })),
      }),
    });
    const [back = []] = await cells([range]);
    const differs = open
      .filter(({ row, column, value }) => {
        return (back[row]?.[column] ?? "") !== sent(value);
      })
      .map(named);
    return { state: "filled", taken, differs };
  }

  return { rewrite, fillIn };
}
