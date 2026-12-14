// What a write reads out of the rows Google answered with (#168, #169, #170,
// #171): what a row still shows, which cells a formula fills, which rows share
// an ID. No request is made here. Moved out of write.ts as it was.
import { value as shownAs, type Value } from "./sheets";
import { ID_COLUMN, type RawRow, sameId } from "./writeRules";
import type { Given, Row } from "./writeTypes";

// A row's `size` cells as the screens show them.
export const shownRow = (row: RawRow, size: number) =>
  Array.from({ length: size }, (_, c) => shownAs(row[c] ?? ""));

// The rows holding this ID, case aside, with their cells.
export const holding = (
  rows: readonly RawRow[],
  id: string,
  size: number,
): Row[] =>
  rows.flatMap((row, index) =>
    sameId(row[ID_COLUMN], id) ? [{ index, cells: shownRow(row, size) }] : [],
  );

// Whether a row read fresh still holds what the app showed of it. The read
// module leaves out a row's empty cells at its end, and shows an error such
// as `#N/A` as no value, as it does an empty cell: a cell holding an error
// never matches, since writing over it would destroy a person's formula. With
// `errors` it does where nothing was shown: a trade's write refuses that cell
// by its formula, and so can name it.
export const stillShows = (
  row: RawRow,
  shown: readonly Value[],
  size: number,
  errors = false,
) =>
  Array.from({ length: size }, (_, c) => row[c] ?? "").every(
    (cell, c) =>
      (errors || cell === "" || shownAs(cell) !== null) &&
      shownAs(cell) === (shown[c] ?? null),
  );

// Whether what a cell shows comes from a formula, given it read as typed: its
// own (a text that begins with "=" shows itself), one elsewhere that fills it,
// or one that shows an error.
export const byFormula = (typed: unknown, shows: unknown) =>
  (typeof typed === "string" && typed.startsWith("=") && typed !== shows) ||
  (typed === "" && shows !== "") ||
  (shows !== "" && shownAs(shows) === null);

// A row's cells but its ID, as read: an error cell counts as content.
export const contentOf = (row: RawRow, size: number) =>
  Array.from({ length: size }, (_, c) =>
    c === ID_COLUMN ? "" : (row[c] ?? ""),
  );

// Whether a new ID is found, after the write, on a row whose other cells are
// those its row was read with: a sort or a hand edit in between is not.
export const landed =
  (before: readonly RawRow[], after: readonly RawRow[], size: number) =>
  ({ index, id }: Given) => {
    const read = contentOf(before[index] ?? [], size);
    return after.some(
      (row) =>
        sameId(row[ID_COLUMN], id) &&
        contentOf(row, size).every((cell, c) => cell === read[c]),
    );
  };

// The rows, read as formulas, whose ID cell one formula to its left may fill
// with the cells around it: an ID written there would turn all it fills into
// an error (decided 2026-12-13, #170). A formula's area is empty as typed but
// for its first cell, so it reaches a row only while every cell down to it,
// from the formula's column to the type's, is empty. One ending at the ID
// column itself is not told from one ending before it, and is missed. A
// formula in the ID column reaches the empty cells under it once one of them
// shows something (`shown`, the same rows as shown).
export function underFormula(
  rows: readonly RawRow[],
  shown: readonly RawRow[],
): Set<number> {
  const under = new Set<number>();
  const reaching = new Set<number>();
  let below: number[] | undefined;
  let fills = false;
  rows.forEach((row, index) => {
    const id = row[ID_COLUMN] ?? "";
    if (id !== "") {
      below = typeof id === "string" && id.startsWith("=") ? [] : undefined;
      fills = false;
    } else if (below) {
      below.push(index);
      fills ||= (shown[index]?.[ID_COLUMN] ?? "") !== "";
      if (fills) for (const one of below) under.add(one);
    }
    for (let column = 0; column < ID_COLUMN; column++) {
      const cell = row[column] ?? "";
      const empty = Array.from(
        { length: ID_COLUMN + 1 - column },
        (_, c) => row[column + 1 + c] ?? "",
      ).every((beside) => beside === "");
      if (!empty) reaching.delete(column);
      else if (typeof cell === "string" && cell.startsWith("="))
        reaching.add(column);
      else if (cell !== "") reaching.delete(column);
    }
    if (reaching.size > 0) under.add(index);
  });
  return under;
}

// The rows of each ID two or more rows show, case aside, in row order: as the
// read module sees them, a formula's ID included.
export function sharing(rows: readonly RawRow[]): number[][] {
  const by = new Map<string, number[]>();
  rows.forEach((row, index) => {
    const cell = row[ID_COLUMN];
    if (typeof cell !== "string" || cell === "") return;
    const key = cell.toUpperCase();
    by.set(key, [...(by.get(key) ?? []), index]);
  });
  return [...by.values()].filter((held) => held.length > 1);
}

// The rows of a read that share IDs, as `splitIds` counts them, as one text
// that changes when any of their cells or places does; none when no two rows
// share one.
export function sharedRows(rows: readonly RawRow[]): string | undefined {
  const groups = sharing(rows);
  if (groups.length === 0) return undefined;
  return JSON.stringify(groups.map((held) => held.map((i) => [i, rows[i]])));
}
