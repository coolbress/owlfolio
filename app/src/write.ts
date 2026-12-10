// The one module that writes cells (#168): every later write goes through it.
// This file starts with the rules a write is made by; the operation that sends
// a new trade comes next and uses them.
//
// Decided 2026-12-06, kept after #157's experiment 7: no Sheets write is
// conditional and nothing locks a row, so a write can be lost; a new trade
// goes on the topmost blank row of the prepared block, with a new ID, in one
// update, and is read back. Rules for every operation: refuse a sheet of
// another contract version; send `RAW`, never a formula; write at a row chosen
// from a fresh read, never a row added or inserted per trade (an inserted row
// moves the rows below, #3); an empty cell goes as "", never `null`; one write
// at a time; Google's "too many requests" is request.ts' to wait out (#164),
// never this module's.
import type { Value } from "./sheets";

// Crockford base32: no I, L, O or U (#70).
const CROCKFORD = "0123456789ABCDEFGHJKMNPQRSTVWXYZ";

// The one place a value takes the form it is sent in. Experiment 4 of #157
// (writing under a region whose decimal mark is a comma) has not run yet: a
// number goes as a JSON number, which no locale changes, a day as its day
// number, a text as itself, and no value as "".
export function sent(value: Value): string | number | boolean {
  if (value === null) return "";
  if (typeof value === "number" && !Number.isFinite(value)) {
    throw new Error("only a finite number is written");
  }
  return value;
}

// A new ID in #70's form, `t` and 8 Crockford base32 characters, unlike every
// ID given in upper case: an ID is read without regard to case. `random` is in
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

// The IDs of the rows read, in upper case, for `newId`. `column` is the ID's
// index in a row (D, the hidden ID, in `owl_trades`).
export function takenIds(
  rows: readonly (readonly Value[])[],
  column: number,
): Set<string> {
  const taken = new Set<string>();
  for (const row of rows) {
    const cell = row[column];
    if (typeof cell === "string" && cell !== "") taken.add(cell.toUpperCase());
  }
  return taken;
}

const blank = (row: readonly Value[] | undefined) =>
  !row || row.every((cell) => cell === null);

// The topmost blank row of the prepared block, as an index into it, skipping
// the rows given; none when every row holds something. A row a delete left is
// reused: one day's trades are worked out by type, not row (#71).
export function topBlank(
  rows: readonly (readonly Value[])[],
  size: number,
  skip: ReadonlySet<number> = new Set(),
): number | undefined {
  for (let r = 0; r < size; r++) {
    if (!skip.has(r) && blank(rows[r])) return r;
  }
  return undefined;
}

// A column's letters from its index: 0 is A, 26 is AA.
function letters(index: number): string {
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
  const title = `'${block.title.replaceAll("'", "''")}'`;
  const first = letters(block.startColumnIndex);
  const last = letters(block.endColumnIndex - 1);
  return `${title}!${first}${row}:${last}${row}`;
}
