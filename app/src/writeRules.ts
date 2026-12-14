// The rules a write is made by that need no request (#168): how a value is
// sent, an ID is made and told apart, a blank row is found, a cell is
// named. Moved out of write.ts as it was; write.ts still exports what its
// callers use.
import type { Value } from "./sheets";

// Crockford base32: no I, L, O or U (#70).
const CROCKFORD = "0123456789ABCDEFGHJKMNPQRSTVWXYZ";

// The one place a value takes the form it is sent in. Experiment 4 of #157
// (writing under a region whose decimal mark is a comma) has not run yet: a
// number goes as a JSON number, which no locale changes, a day as its day
// number, a text as itself, and no value as "". `null` here means "this cell
// is to be empty"; a value read back from the sheet is never passed through,
// since a read's `null` may be an error cell.
export function sent(value: Value): string | number | boolean {
  if (value === null) return "";
  if (typeof value === "number" && !Number.isFinite(value)) {
    throw new Error("only a finite number is written");
  }
  return value;
}

// `owl_trades`' column D, the hidden ID (#70), as an index into a row.
export const ID_COLUMN = 3;
// Column A, a trade's day, as an index into a row.
export const DAY_COLUMN = 0;
// Column B, the hidden Order: the first version leaves it empty (#168).
export const ORDER_COLUMN = 1;

// A new ID in #70's form, `t` and 8 Crockford base32 characters. `taken` holds
// the IDs read, in upper case (`takenIds`): an ID is read without regard to
// case, so a draw that matches one in any case is drawn again. `random` is in
// [0, 1).
export function newId(taken: ReadonlySet<string>, random: () => number) {
  for (;;) {
    let id = "t";
    for (let i = 0; i < 8; i++) {
      id += CROCKFORD[Math.floor(random() * CROCKFORD.length)];
    }
    if (!taken.has(id.toUpperCase())) return id;
  }
}

// Whether a cell read holds this ID: an ID is read without regard to case.
export const sameId = (cell: unknown, id: string) =>
  typeof cell === "string" && cell.toUpperCase() === id.toUpperCase();

// The IDs of the trade rows read, in upper case, for `newId`.
export function takenIds(rows: readonly RawRow[]): Set<string> {
  const taken = new Set<string>();
  for (const row of rows) {
    const cell = row[ID_COLUMN];
    if (typeof cell === "string" && cell !== "") taken.add(cell.toUpperCase());
  }
  return taken;
}

// The IDs kept on the phone that these trade rows no longer hold: for the
// delayed check, and for the next refresh on the rows the read module gives.
export const missingIds = (ids: readonly string[], rows: readonly RawRow[]) => {
  const held = takenIds(rows);
  return ids.filter((id) => !held.has(id.toUpperCase()));
};

// Rows as Google answers them, unformatted, before sheets.ts turns an error
// such as `#REF!` into no value: a row holding only an error is not blank, and
// writing there would destroy what the person typed.
export type RawRow = readonly unknown[];

export const blank = (row: RawRow | undefined) =>
  !row || row.every((cell) => cell === undefined || cell === "");

// The topmost blank row of the prepared block, as an index into it; none when
// every row holds something. A row a delete left is reused: one day's trades
// are worked out by type, not row (#71). `skip` holds rows another write was
// seen to take: a fresh read may not show that write yet, and the retry goes
// to the next blank row (#168, step 4).
export function topBlank(
  rows: readonly RawRow[],
  size: number,
  skip: ReadonlySet<number> = new Set(),
): number | undefined {
  for (let r = 0; r < size; r++) {
    if (!skip.has(r) && blank(rows[r])) return r;
  }
  return undefined;
}

// A column's letters from its index: 0 is A, 26 is AA.
export function letters(index: number): string {
  let name = "";
  for (let n = index + 1; n > 0; n = Math.floor((n - 1) / 26)) {
    name = String.fromCharCode(65 + ((n - 1) % 26)) + name;
  }
  return name;
}

// Where a named range is: its sheet's title and its grid, as the sheet's
// named ranges give it, rows and columns counted from 0.
export type Block = {
  title: string;
  startRowIndex: number;
  startColumnIndex: number;
  endColumnIndex: number;
};

// The address of the block's row `index`: the sheet's title, quoted, then the
// row's first and last cells. Every part comes from the named range.
export function rowAddress(block: Block, index: number): string {
  const row = block.startRowIndex + index + 1;
  const first = letters(block.startColumnIndex);
  const last = letters(block.endColumnIndex - 1);
  return `${quoted(block.title)}!${first}${row}:${last}${row}`;
}

export const quoted = (title: string) => `'${title.replaceAll("'", "''")}'`;

// A cell of a named range, by its row and column counted from the range's
// first, as the sheet names it: `B4`.
export const cellName = (
  block: Omit<Block, "title">,
  row: number,
  column: number,
) =>
  `${letters(block.startColumnIndex + column)}${block.startRowIndex + row + 1}`;

// The first row whose column A holds this code, matched as the sheet matches
// it: trimmed, without regard to case, a code typed as a number (`7203`)
// included; -1 when none does.
export const codeRow = (rows: readonly RawRow[], code: string) =>
  rows.findIndex((row) => {
    const cell = row[0];
    if (typeof cell !== "string" && typeof cell !== "number") return false;
    const text = String(cell).trim();
    return text !== "" && text.toUpperCase() === code.trim().toUpperCase();
  });
