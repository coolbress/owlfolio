// The one module that writes cells (#168): every later write goes through it.
// The rules a write is made by, then `openWriter`, which saves a new trade
// and finds, changes and empties an existing one, and gives trades typed by
// hand an ID (#170) and a copied row its own (#171); on any other name the
// app writes, it fills blank cells and changes a row, and it writes a code's
// typed price with its day (#174).
//
// Decided 2026-12-06, kept after #157's experiment 7: no Sheets write is
// conditional and nothing locks a row, so a write can be lost; a new trade
// goes on the topmost blank row of the prepared block, with a new ID, in one
// update, and is read back. Rules for every operation: refuse a sheet of
// another contract version; send `RAW`, never a formula; write at a row chosen
// from a fresh read, never a row added or inserted per trade (an inserted row
// moves the rows below, #3); an empty cell goes as "", never `null`; one write
// at a time; Google's "too many requests" is request.ts' to wait out (#164),
// never this module's. Values only, with one exception: a typed price's date
// cell also takes its date format (#174, decided 2026-12-11).
//
// A change to an existing row (#169) is made only if a fresh read still shows
// what the app showed, and is read back. Measured in #4: a gap between check
// and write remains. Nothing on Google's side closes it: a change typed in
// that gap is overwritten, and only the read-back after the write notices it.
// A trade's edit sends only the cells it changes, and none that a formula
// fills (#179, decided 2026-12-13); a trade with a formula in any cell is not
// emptied (#180, decided 2026-12-13).
import contract from "../contract.json" with { type: "json" };
import { Busy, type Clock, type Fetch, realClock, send } from "./request";
import { GATE, value as shownAs, type Value, versionOf } from "./sheets";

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
const DAY_COLUMN = 0;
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
const sameId = (cell: unknown, id: string) =>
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
type RawRow = readonly unknown[];

const blank = (row: RawRow | undefined) =>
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
  const first = letters(block.startColumnIndex);
  const last = letters(block.endColumnIndex - 1);
  return `${quoted(block.title)}!${first}${row}:${last}${row}`;
}

const quoted = (title: string) => `'${title.replaceAll("'", "''")}'`;

// A cell of a named range, by its row and column counted from the range's
// first, as the sheet names it: `B4`.
const cellName = (block: Omit<Block, "title">, row: number, column: number) =>
  `${letters(block.startColumnIndex + column)}${block.startRowIndex + row + 1}`;

const API = "https://sheets.googleapis.com/v4/spreadsheets/";
const TRADES = "owl_trades";
// The names beside the trades, on their rows, which stretch with the block
// (#153).
const TRADE_CHECKS = ["owl_trade_checks", "owl_trade_check_levels"] as const;
// Rows tried before a save stops, the trade kept (#168, step 4).
const TRIES = 3;
// Rows added when the block is full (#183).
const GROWTH = 1000;

type Trouble = "signedOut" | "busy" | "unreachable" | "failed";

// Another contract version, or none (`sheet` absent): nothing written.
type Other = { state: "other"; sheet?: number; app: number };

export type Checked =
  | { state: "checked"; missing: string[] }
  | Other
  | { state: Trouble };

export type Saved =
  // On the block's row `index`, after `retries` rows another write took.
  | { state: "saved"; id: string; index: number; retries: number }
  // A retry's ID was already on row `index` (counted from the block's first
  // row, as the sheet has it): nothing written.
  | { state: "found"; id: string; index: number }
  // Another write took each of three rows: nothing of this trade is saved.
  | { state: "lost"; id: string }
  // The block had no blank row, and it did not grow (#183): nothing of this
  // trade is written. `name` is the name that did not take the new rows, the
  // trades' or one of their checks'.
  | { state: "notGrown"; name: string }
  | Other
  // A save is still running on this device: nothing written.
  | { state: "saving" }
  // With `id` once an update was sent: it may have landed unseen, so a retry
  // looks for this ID before writing (#168, step 6).
  | { state: Trouble; id?: string };

// A trade row of a fresh read: where it is, counted from the block's first row,
// and its cells as the screens show them.
export type Row = { index: number; cells: Value[] };

// Every row holding the ID: none when the trade is gone, two when a copied row
// shares it.
export type Found =
  | { state: "found"; rows: Row[] }
  | Other
  | { state: Trouble };

export type Edited =
  // Written, and read back: `differs` names each cell that read back
  // otherwise, as when another write lands in between: an emptied trade's by
  // its column, another name's as the sheet names it (`E4`). None for a
  // trade's edit, which answers `moved` then.
  | { state: "edited"; index: number; row: Value[]; differs: string[] }
  // No row holding the ID still shows what the app showed: nothing written.
  | { state: "changed"; rows: Row[] }
  // No row holds the ID: nothing written.
  | { state: "gone" }
  // These rows hold the ID and all show what the app showed: nothing written,
  // since which one the person meant is unknown. An emptying answers it for
  // every row holding the ID, whatever the others show (#180).
  | { state: "shared"; indexes: number[] }
  // Only rows below the write name hold the ID and show what the app showed:
  // nothing written, since a write there is outside the name.
  | { state: "outside"; indexes: number[] }
  // A trade's cells to be written, or its ID cell, hold a formula: the
  // person's, nothing written. `columns` count from the block's first (#179);
  // an emptying writes all twelve (decided 2026-12-13, #180).
  | { state: "formula"; columns: number[] }
  // The sheet changed during a trade's write, on this row as the sheet numbers
  // it (#179): the trade was moved just before it, as by a sort, and the cells
  // may be on another trade, or an emptying may have cleared another; or a
  // cell an edit wrote reads back otherwise.
  | { state: "moved"; row: number; written: true }
  | Other
  | { state: "saving" }
  // `written` once the update was sent: it may have landed unseen, so a fresh
  // read showing the new values is this edit, not someone else's.
  | { state: Trouble; written?: true };

// A cell to fill only while it is blank, counted from its name's first row and
// column; `null` leaves it blank.
export type Blank = { row: number; column: number; value: Value };

export type Filled =
  // `taken` names each cell a fresh read found filled, left alone; the rest
  // went in one request, and `differs` names each that read back otherwise.
  | { state: "filled"; taken: string[]; differs: string[] }
  | Other
  | { state: "saving" }
  | { state: Trouble; written?: true };

// A new ID and the trade row it was made for, counted from the block's first.
export type Given = { index: number; id: string };

export type Ided =
  // `given` landed on the rows they were made for; `taken` are rows whose ID
  // cell a fresh read found filled, left alone; `moved` are IDs not found
  // after the write on a row holding what was read, reported, never repaired;
  // `formulas` are rows whose ID cell holds a formula, kept, not the app's to
  // edit (#170).
  | {
      state: "ided";
      given: Given[];
      taken: number[];
      moved: Given[];
      formulas: number[];
    }
  | Other
  | { state: "saving" }
  | { state: Trouble; written?: true };

export type Split =
  // Rows sharing an ID (#171): the first in row order keeps it, and each other
  // one inside the block was given a new ID. `given` landed on the rows they
  // were made for; `changed` are copies a fresh read found otherwise than the
  // app showed, or whose first row it did, nothing written; `moved` are IDs
  // not found after the write on a row holding what was read; `outside` are
  // copies below the block (#168) and `formulas` copies whose ID cell holds a
  // formula, never written. `first` is the block's first row as the sheet
  // numbers it, so a copy's row is `first` plus its index (#373).
  | {
      state: "split";
      given: Given[];
      changed: number[];
      moved: Given[];
      outside: number[];
      formulas: number[];
      first: number;
    }
  | Other
  | { state: "saving" }
  | { state: Trouble; written?: true };

// A typed price's place (#154, #174): column E of the code's settings row, and
// its day on that row of the date's name, which a sheet before #154 lacks.
const SETTINGS = "owl_ticker_settings";
const DATES = "owl_manual_price_dates";
export const PRICE_COLUMN = 4;
// The typed price's date as the template formats it (#154).
const DATE_FORMAT = { type: "DATE", pattern: "yyyy-mm-dd" } as const;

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

// What the app showed of a code's typed price, as its last read gave them: the
// code's settings row and that row's day, or no row when the read had none.
export type PriceShown = { row?: readonly Value[]; day?: Value };

export type Priced =
  // Written to the settings' row `index` and read back; `differs` names each
  // cell that read back otherwise. No index: no price and no row, nothing to
  // write.
  | { state: "priced"; index?: number; differs: string[] }
  // The code's row is not what the app showed, or a row for it came or went:
  // nothing written. `price` is the code's typed price now, none without one.
  | { state: "changed"; price: Value }
  // The code's price or date cell, named in `cells` (`E5`), holds a formula:
  // the person's, nothing written (#170's stance on a formula ID cell).
  | { state: "formula"; cells: string[] }
  // No row for the code and no blank row: nothing written.
  | { state: "full" }
  | Other
  | { state: "saving" }
  | { state: Trouble; written?: true };

// The saved rates (#175): each foreign currency's rate and code on its row of
// the currency table, and the day the rate was saved, on that row of the day's
// name, which a sheet before #130 lacks.
const SAVED_RATES = "owl_saved_rates";
const RATE_DATES = "owl_saved_rate_dates";

// A rate to keep, on row `index` of the currency table (the base's is 0), as
// its currency `code`'s.
export type RateRow = { index: number; rate: number; code: string };

export type Rated =
  // Written, each row on the saved rates' row of its currency.
  | { state: "rated" }
  | Other
  | { state: "saving" }
  | { state: Trouble; written?: true };

// Who may write a name: the contract's word for the app (`read` or `write`).
const NAMES: Record<string, { app: string } | undefined> = contract.names;

const INDEXES = [
  "sheetId",
  "startRowIndex",
  "endRowIndex",
  "startColumnIndex",
  "endColumnIndex",
] as const;
type Grid = Record<(typeof INDEXES)[number], number>;

// Google leaves a zero index out of its JSON.
const grid = (range: Partial<Grid> = {}) =>
  Object.fromEntries(INDEXES.map((k) => [k, range[k] ?? 0])) as Grid;

// A range's answer is matched by where it starts: Google does not promise
// the order asked, and may echo an open range with its last row filled in.
const start = ({ sheetId, startRowIndex, startColumnIndex }: Partial<Grid>) =>
  `${sheetId ?? 0}:${startRowIndex ?? 0}:${startColumnIndex ?? 0}`;

const width = (block: Grid) => block.endColumnIndex - block.startColumnIndex;

// A row's `size` cells as the screens show them.
const shownRow = (row: RawRow, size: number) =>
  Array.from({ length: size }, (_, c) => shownAs(row[c] ?? ""));

// The rows holding this ID, case aside, with their cells.
const holding = (rows: readonly RawRow[], id: string, size: number): Row[] =>
  rows.flatMap((row, index) =>
    sameId(row[ID_COLUMN], id) ? [{ index, cells: shownRow(row, size) }] : [],
  );

// Whether a row read fresh still holds what the app showed of it. The read
// module leaves out a row's empty cells at its end, and shows an error such
// as `#N/A` as no value, as it does an empty cell: a cell holding an error
// never matches, since writing over it would destroy a person's formula. With
// `errors` it does where nothing was shown: a trade's write refuses that cell
// by its formula, and so can name it.
const stillShows = (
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
const byFormula = (typed: unknown, shows: unknown) =>
  (typeof typed === "string" && typed.startsWith("=") && typed !== shows) ||
  (typed === "" && shows !== "") ||
  (shows !== "" && shownAs(shows) === null);

// A row's cells but its ID, as read: an error cell counts as content.
const contentOf = (row: RawRow, size: number) =>
  Array.from({ length: size }, (_, c) =>
    c === ID_COLUMN ? "" : (row[c] ?? ""),
  );

// Whether a new ID is found, after the write, on a row whose other cells are
// those its row was read with: a sort or a hand edit in between is not.
const landed =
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
function underFormula(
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
function sharing(rows: readonly RawRow[]): number[][] {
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

// Ends a save with the trouble it met.
class Stop {
  constructor(readonly state: Trouble) {}
}

export function openWriter(
  id: string,
  token: () => string | undefined,
  fetcher: Fetch = (url, init) => fetch(url, init),
  clock: Clock = realClock,
) {
  const base = API + encodeURIComponent(id);
  // One save at a time (#168): Sheets has no lock, and two saves from one
  // phone would race each other for the same blank row. The lock is this
  // writer's, so the app keeps one writer per sheet.
  let saving = false;
  // Set while the lock is held by a write that gives IDs (#170, #171): the
  // app starts it by itself on a read, so a save that meets it waits for its
  // end (#453) instead of answering `saving`. It never rejects.
  let idWrite: Promise<void> | undefined;

  // Every request goes through request.ts' `send`, which waits out Google's
  // "too many requests"; throws a `Stop` when Google gives no good answer.
  async function ask(url: string, init: RequestInit = {}) {
    const held = token();
    if (!held) throw new Stop("signedOut");
    let response: Response;
    try {
      response = await send(
        fetcher,
        url,
        {
          ...init,
          headers: {
            Authorization: `Bearer ${held}`,
            ...(init.body && { "Content-Type": "application/json" }),
          },
        },
        clock,
      );
    } catch (error) {
      throw new Stop(error instanceof Busy ? "busy" : "failed");
    }
    if (response.status === 401) throw new Stop("signedOut");
    if (response.status === 403 || response.status === 404) {
      throw new Stop("unreachable");
    }
    if (!response.ok) throw new Stop("failed");
    return response.json();
  }

  // The cells of each range, unformatted, an error left as Google gives it;
  // as formulas, a formula's text in place of what it shows.
  async function cells(
    ranges: Partial<Grid>[],
    render: "UNFORMATTED_VALUE" | "FORMULA" = "UNFORMATTED_VALUE",
  ): Promise<unknown[][][]> {
    const fields = "valueRanges(dataFilters,valueRange.values)";
    const answer = await ask(
      `${base}/values:batchGetByDataFilter?fields=${encodeURIComponent(fields)}`,
      {
        method: "POST",
        body: JSON.stringify({
          dataFilters: ranges.map((gridRange) => ({ gridRange })),
          majorDimension: "ROWS",
          valueRenderOption: render,
          dateTimeRenderOption: "SERIAL_NUMBER",
        }),
      },
    );
    const got = new Map<string, unknown[][]>();
    for (const matched of answer.valueRanges ?? []) {
      for (const { gridRange } of matched.dataFilters ?? []) {
        got.set(start(gridRange), matched.valueRange?.values ?? []);
      }
    }
    return ranges.map((range) => got.get(start(range)) ?? []);
  }

  // Every name's grid, and each sheet's title by its ID.
  async function located() {
    const fields = "namedRanges(name,range),sheets.properties(sheetId,title)";
    const answer = await ask(`${base}?fields=${encodeURIComponent(fields)}`);
    const named = new Map<string, Grid>();
    for (const { name, range } of answer.namedRanges ?? []) {
      named.set(name, grid(range));
    }
    const titles = new Map<number, string>();
    for (const { properties } of answer.sheets ?? []) {
      titles.set(properties?.sheetId ?? 0, properties?.title);
    }
    return { named, titles };
  }

  // Where a name (the trades, unless another is given) and the version are,
  // with the name's sheet title.
  async function locate(name: string = TRADES) {
    const { named, titles } = await located();
    const trades = named.get(name);
    const title = trades && titles.get(trades.sheetId);
    return { version: named.get(GATE[0]), trades, title };
  }

  // A fresh read of the version, then of each range. Unlike the read module,
  // no refusal is kept: every save and check reads the version again. As
  // formulas, a formula's text shows in place of its value; the version is a
  // number the template writes, read alike either way.
  async function freshAll(
    version: Grid,
    ranges: Partial<Grid>[],
    render?: "FORMULA",
  ): Promise<unknown[][][] | Other> {
    const [gate, ...got] = await cells([version, ...ranges], render);
    const sheet = versionOf(gate?.[0]?.[0]);
    if (sheet === contract.version) return ranges.map((_, i) => got[i] ?? []);
    return {
      state: "other",
      ...(typeof sheet === "number" && { sheet }),
      app: contract.version,
    };
  }

  // One range read fresh: for the trades, every row to the sheet's end, so a
  // new ID differs from one typed below the block too.
  async function fresh(
    version: Grid,
    open: Partial<Grid>,
    render?: "FORMULA",
  ): Promise<unknown[][] | Other> {
    const got = await freshAll(version, [open], render);
    return Array.isArray(got) ? (got[0] ?? []) : got;
  }

  // Decided 2026-12-14, as for a typed price's day (#174): a trade's day
  // written takes its cell's date format too, since a sheet Drive converted
  // from the template shows a day number in an empty cell as a number (#377).
  // Only the day cell written (the block's first column) is sent, before the
  // value, so a refusal leaves the sheet as it was. No day, no format.
  async function formatDay(block: Grid, index: number, day: unknown) {
    if (typeof day !== "number") return;
    const line = block.startRowIndex + index;
    await ask(`${base}:batchUpdate`, {
      method: "POST",
      body: JSON.stringify({
        requests: [
          {
            repeatCell: {
              range: {
                sheetId: block.sheetId,
                startRowIndex: line,
                endRowIndex: line + 1,
                startColumnIndex: block.startColumnIndex,
                endColumnIndex: block.startColumnIndex + 1,
              },
              cell: { userEnteredFormat: { numberFormat: DATE_FORMAT } },
              fields: "userEnteredFormat.numberFormat",
            },
          },
        ],
      }),
    });
  }

  // One row's cells, sent `RAW` in one `values.update`.
  async function put(address: string, row: readonly unknown[]) {
    await ask(
      `${base}/values/${encodeURIComponent(address)}?valueInputOption=RAW`,
      {
        method: "PUT",
        body: JSON.stringify({
          range: address,
          majorDimension: "ROWS",
          values: [row],
        }),
      },
    );
  }

  // The block's row `index` read again, for a read-back. Only the grid's own
  // fields are sent: Google refuses a range carrying any other, such as the
  // sheet's title an edit's block holds, and a change that landed was said
  // failed (#177, 2026-12-10).
  async function rowAt(block: Grid, index: number) {
    const at = block.startRowIndex + index;
    const [back = []] = await cells([
      { ...grid(block), startRowIndex: at, endRowIndex: at + 1 },
    ]);
    return back[0] ?? [];
  }

  // The trades' block with its sheet's title, and every trade row read fresh;
  // or why there are none.
  async function readTrades(render?: "FORMULA") {
    const { version, trades, title } = await locate();
    if (!version) return { state: "other", app: contract.version } as const;
    if (!trades || title === undefined) return { state: "failed" } as const;
    const { endRowIndex: _, ...open } = trades;
    const rows = await fresh(version, open, render);
    if (!Array.isArray(rows)) return rows;
    return { state: "read", block: { ...trades, title }, rows } as const;
  }

  // The check after a save (#168, step 5): which of these IDs the sheet no
  // longer holds. The caller runs it a few seconds after a save; a missing
  // trade is asked about, never written again by itself.
  async function check(ids: readonly string[]): Promise<Checked> {
    try {
      const { version, trades } = await locate();
      if (!version) return { state: "other", app: contract.version };
      if (!trades) return { state: "failed" };
      const { endRowIndex: _, ...open } = trades;
      const rows = await fresh(version, open);
      if (!Array.isArray(rows)) return rows;
      return { state: "checked", missing: missingIds(ids, rows) };
    } catch (error) {
      return { state: error instanceof Stop ? error.state : "failed" };
    }
  }

  // The block grown by `GROWTH` rows, the module's only row insertion (#183):
  // one `InsertDimension` before the block's last row, in one atomic request,
  // so no trade row moves and what stretches with a range inside it (names,
  // validation, formats, filter) takes the new rows too, as experiment 14 of
  // #157 measured. Its names are then read again: the size the trades' block
  // has now, or the name that did not take the new rows.
  async function grow(block: Grid, size: number): Promise<number | string> {
    const at = block.endRowIndex - 1;
    const rowsOf = async (name: string) => {
      const range = (await located()).named.get(name);
      return range && range.endRowIndex - range.startRowIndex;
    };
    // Another device grew it since this save read the block: a second insertion
    // at the old place would push that device's trade down, so it is not sent.
    // The rows are read again by the caller.
    const current = await rowsOf(TRADES);
    if (current !== undefined && current > size) return current;
    await ask(`${base}:batchUpdate`, {
      method: "POST",
      body: JSON.stringify({
        requests: [
          {
            insertDimension: {
              range: {
                sheetId: block.sheetId,
                dimension: "ROWS",
                startIndex: at,
                endIndex: at + GROWTH,
              },
              inheritFromBefore: true,
            },
          },
        ],
      }),
    });
    const now = await rowsOf(TRADES);
    if (now === undefined || now < size + GROWTH) return TRADES;
    // A name beside the trades that did not stretch would hold rows that no
    // longer match theirs.
    for (const name of TRADE_CHECKS) {
      const rows = await rowsOf(name);
      if (rows !== undefined && rows !== now) return name;
    }
    return now;
  }

  // A new trade, its twelve cells as the save screen gives them: the ID and
  // the Order are this module's (#168, steps 1 to 4).
  async function place(
    trade: readonly Value[],
    sending: { id: string },
    earlier: string | undefined,
  ): Promise<Saved> {
    const { version, trades, title } = await locate();
    if (!version) return { state: "other", app: contract.version };
    if (!trades || title === undefined) return { state: "failed" };
    if (trade.length !== width(trades)) {
      throw new Error("a trade fills each of the block's columns");
    }
    let size = trades.endRowIndex - trades.startRowIndex;
    const { endRowIndex: _, ...open } = trades;
    const skip = new Set<number>();
    // A retry keeps its ID, so a write that landed unseen is found by it.
    let made = earlier ?? "";
    let grown = false;
    for (let tries = 0; tries < TRIES; tries++) {
      const rows = await fresh(version, open);
      if (!Array.isArray(rows)) return rows;
      // Before a retry writes, its ID is looked for (#168, step 6): a timeout
      // may have hidden an update that arrived.
      if (earlier !== undefined) {
        const at = rows.findIndex((row) => sameId(row[ID_COLUMN], earlier));
        if (at >= 0) {
          const id = String(rows[at]?.[ID_COLUMN]);
          return { state: "found", id, index: at };
        }
      }
      const taken = takenIds(rows);
      if (made === "" || taken.has(made.toUpperCase())) {
        made = newId(taken, clock.random);
      }
      const index = topBlank(rows, size, skip);
      if (index === undefined) {
        // Full: grown once, then the rows are read again and the trade goes
        // to the first new one. Growing is no try of the trade's.
        if (grown) return { state: "notGrown", name: TRADES };
        grown = true;
        const now = await grow(trades, size);
        if (typeof now === "string") return { state: "notGrown", name: now };
        size = now;
        tries -= 1;
        continue;
      }
      const row = trade.map((value, c) =>
        c === ID_COLUMN ? made : c === ORDER_COLUMN ? "" : sent(value),
      );
      await formatDay(trades, index, row[DAY_COLUMN]);
      sending.id = made;
      await put(rowAddress({ ...trades, title }, index), row);
      // Read back: this ID and the other cells as sent, or another write won.
      const got = await rowAt(trades, index);
      if (row.every((cell, c) => (got[c] ?? "") === cell)) {
        return { state: "saved", id: made, index, retries: tries };
      }
      skip.add(index);
    }
    return { state: "lost", id: made };
  }

  // `earlier` is the ID an earlier save of this trade answered with trouble:
  // its update may have landed, so it is looked for before anything is written.
  async function save(
    trade: readonly Value[],
    earlier?: string,
  ): Promise<Saved> {
    // A save meeting an ID write waits for it, then runs as any save does; one
    // that meets another save, or another kind of write, is refused as ever.
    while (saving && idWrite) await idWrite;
    if (saving) return { state: "saving" };
    saving = true;
    // The ID of this save once an update carrying it may have been sent.
    const sending = { id: earlier ?? "" };
    try {
      return await place(trade, sending, earlier);
    } catch (error) {
      const state = error instanceof Stop ? error.state : "failed";
      return { state, ...(sending.id !== "" && { id: sending.id }) };
    } finally {
      saving = false;
    }
  }

  // The rows holding a trade's ID now: a sorted sheet makes a row number good
  // for one read only, so a trade is found by its ID each time.
  async function find(id: string): Promise<Found> {
    try {
      const got = await readTrades();
      if (got.state !== "read") return got;
      return { state: "found", rows: holding(got.rows, id, width(got.block)) };
    } catch (error) {
      return { state: error instanceof Stop ? error.state : "failed" };
    }
  }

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

  // `price`'s work, run under the lock (#174): the table and the dates are read
  // fresh, the code's row is written only if it still shows what the app
  // showed, and a new code takes the topmost row blank in both. Its cells go
  // in one request and are read back; #4's gap holds here as for `update`.
  async function typePrice(
    code: string,
    shown: PriceShown,
    price: number | null,
    day: number,
    sending: { written: boolean },
  ): Promise<Priced> {
    if (price !== null && !(Number.isFinite(price) && price > 0)) {
      throw new Error("a typed price is a finite number above 0");
    }
    if (!Number.isInteger(day) || day <= 0) {
      throw new Error("a typed price's day is a day number");
    }
    if (code.trim() === "") throw new Error("a typed price has a code");
    if ([SETTINGS, DATES].some((name) => NAMES[name]?.app !== "write")) {
      throw new Error("only a name the contract gives the app is written");
    }
    const { named, titles } = await located();
    const version = named.get(GATE[0]);
    if (!version) return { state: "other", app: contract.version };
    const table = named.get(SETTINGS);
    const title = table && titles.get(table.sheetId);
    if (!table || title === undefined) return { state: "failed" };
    const dates = named.get(DATES);
    const datesTitle = dates && titles.get(dates.sheetId);
    const dated = dates !== undefined && datesTitle !== undefined;
    const got = await freshAll(version, dated ? [table, dates] : [table]);
    if (!Array.isArray(got)) return got;
    const [rows = [], days = []] = got;
    const at = codeRow(rows, code);
    const still =
      at < 0
        ? shown.row === undefined
        : shown.row !== undefined &&
          stillShows(rows[at] ?? [], shown.row, width(table)) &&
          (!dated || stillShows(days[at] ?? [], [shown.day ?? null], 1));
    if (!still) {
      const now = at < 0 ? "" : (rows[at]?.[PRICE_COLUMN] ?? "");
      return { state: "changed", price: shownAs(now) };
    }
    if (at < 0 && price === null) return { state: "priced", differs: [] };
    // Read as formulas too: a formula is the person's cell, never written
    // over, even where what it shows is what the app read (#170). A new code
    // never takes a row holding one, even one showing nothing.
    const [asTyped = [], daysTyped = []] = await cells(
      dated ? [table, dates] : [table],
      "FORMULA",
    );
    const isFormula = (cell: unknown) =>
      typeof cell === "string" && cell.startsWith("=");
    if (at >= 0) {
      const kept = [
        ...(isFormula(asTyped[at]?.[PRICE_COLUMN])
          ? [cellName(table, at, PRICE_COLUMN)]
          : []),
        ...(dated && isFormula(daysTyped[at]?.[0])
          ? [cellName(dates, at, 0)]
          : []),
      ];
      if (kept.length > 0) return { state: "formula", cells: kept };
    }
    let index = at;
    if (index < 0) {
      const height = table.endRowIndex - table.startRowIndex;
      index =
        Array.from({ length: height }, (_, r) => r).find(
          (r) =>
            blank(rows[r]) &&
            blank(asTyped[r]) &&
            (!dated || (blank(days[r]) && blank(daysTyped[r]))),
        ) ?? -1;
      if (index < 0) return { state: "full" };
    }
    const row = index;
    // Each cell with the range it lies in (0 the table, 1 the dates).
    const writes = [
      // A text, sent `RAW`: `005930` keeps its zeros.
      ...(at < 0 ? [{ range: 0, column: 0, value: code }] : []),
      { range: 0, column: PRICE_COLUMN, value: price },
      ...(dated
        ? [{ range: 1, column: 0, value: price === null ? null : day }]
        : []),
    ];
    const where = [
      { grid: table, title },
      { grid: dates ?? table, title: datesTitle ?? title },
    ] as const;
    const placeOf = (cell: (typeof writes)[number]) =>
      where[cell.range] ?? where[0];
    const short = (cell: (typeof writes)[number]) =>
      cellName(placeOf(cell).grid, row, cell.column);
    const address = (cell: (typeof writes)[number]) =>
      `${quoted(placeOf(cell).title)}!${short(cell)}`;
    // Decided 2026-12-11, the one exception to #168's "values only": a date
    // written takes its cell's date format too, since a sheet made from the
    // template was seen holding that column as "Automatic", 46367 shown as a
    // number. Only that cell's number format is sent; the price cell's, and a
    // cleared date's, are left as they are. Sent first: refused, nothing of
    // the price is written.
    if (dated && dates && price !== null) {
      const line = dates.startRowIndex + row;
      await ask(`${base}:batchUpdate`, {
        method: "POST",
        body: JSON.stringify({
          requests: [
            {
              repeatCell: {
                range: {
                  sheetId: dates.sheetId,
                  startRowIndex: line,
                  endRowIndex: line + 1,
                  startColumnIndex: dates.startColumnIndex,
                  endColumnIndex: dates.startColumnIndex + 1,
                },
                cell: { userEnteredFormat: { numberFormat: DATE_FORMAT } },
                fields: "userEnteredFormat.numberFormat",
              },
            },
          ],
        }),
      });
    }
    sending.written = true;
    await ask(`${base}/values:batchUpdate`, {
      method: "POST",
      body: JSON.stringify({
        valueInputOption: "RAW",
        data: writes.map((cell) => ({
          range: address(cell),
          majorDimension: "ROWS",
          values: [[sent(cell.value)]],
        })),
      }),
    });
    const back = await cells(dated ? [table, dates] : [table]);
    const differs = writes
      .filter(
        ({ range, column, value }) =>
          (back[range]?.[row]?.[column] ?? "") !== sent(value),
      )
      .map(short);
    return { state: "priced", index: row, differs };
  }

  // `rates`' work, run under the lock (#175): each row's rate and code, and the
  // day beside them where the sheet has the day's name, in one request, as
  // `price` writes its cells. The saved cells are the app's alone and the sheet
  // takes a saved rate only on the code beside it, so a row that moved since
  // the read is a rate the sheet leaves unused until the next refresh writes
  // it again: nothing is compared before writing. The base's own row (0) is
  // never written.
  async function keepRates(
    rows: readonly RateRow[],
    day: number,
    sending: { written: boolean },
  ): Promise<Rated> {
    if (!Number.isInteger(day) || day <= 0) {
      throw new Error("a saved rate's day is a day number");
    }
    for (const { rate, code } of rows) {
      if (!(Number.isFinite(rate) && rate > 0)) {
        throw new Error("a saved rate is a finite number above 0");
      }
      if (code.trim() === "") throw new Error("a saved rate has a code");
    }
    if (
      [SAVED_RATES, RATE_DATES].some((name) => NAMES[name]?.app !== "write")
    ) {
      throw new Error("only a name the contract gives the app is written");
    }
    const { named, titles } = await located();
    const version = named.get(GATE[0]);
    if (!version) return { state: "other", app: contract.version };
    const saved = named.get(SAVED_RATES);
    const title = saved && titles.get(saved.sheetId);
    if (!saved || title === undefined) return { state: "failed" };
    const height = saved.endRowIndex - saved.startRowIndex;
    if (rows.some(({ index }) => index < 1 || index >= height)) {
      throw new Error(
        "a rate is written inside its name, not on the base's row",
      );
    }
    const dates = named.get(RATE_DATES);
    const datesTitle = dates && titles.get(dates.sheetId);
    const dated = dates !== undefined && datesTitle !== undefined;
    const gate = await freshAll(version, []);
    if (!Array.isArray(gate)) return gate;
    // Decided 2026-12-11, as for a typed price's day: a day written takes its
    // cell's date format too, sent first, so a refusal leaves the sheet as it
    // was. Only the cells written.
    if (dated && dates) {
      await ask(`${base}:batchUpdate`, {
        method: "POST",
        body: JSON.stringify({
          requests: rows.map(({ index }) => {
            const line = dates.startRowIndex + index;
            return {
              repeatCell: {
                range: {
                  sheetId: dates.sheetId,
                  startRowIndex: line,
                  endRowIndex: line + 1,
                  startColumnIndex: dates.startColumnIndex,
                  endColumnIndex: dates.startColumnIndex + 1,
                },
                cell: { userEnteredFormat: { numberFormat: DATE_FORMAT } },
                fields: "userEnteredFormat.numberFormat",
              },
            };
          }),
        }),
      });
    }
    const at = (
      grid: Omit<Block, "title">,
      title: string,
      row: number,
      c = 0,
    ) => `${quoted(title)}!${cellName(grid, row, c)}`;
    sending.written = true;
    await ask(`${base}/values:batchUpdate`, {
      method: "POST",
      body: JSON.stringify({
        valueInputOption: "RAW",
        data: rows
          .flatMap(({ index, rate, code }) => [
            { range: at(saved, title, index), values: [[sent(rate)]] },
            { range: at(saved, title, index, 1), values: [[code]] },
            ...(dated && dates
              ? [{ range: at(dates, datesTitle, index), values: [[day]] }]
              : []),
          ])
          .map((cell) => ({ ...cell, majorDimension: "ROWS" })),
      }),
    });
    return { state: "rated" };
  }

  // One write at a time, a save's lock shared: `written` once a write was
  // sent, since trouble after it may hide a write that landed.
  // `ids` marks a write that gives IDs, which a save waits for (#453).
  async function locked<T>(
    work: (sending: { written: boolean }) => Promise<T>,
    ids = false,
  ): Promise<T | { state: "saving" } | { state: Trouble; written?: true }> {
    if (saving) return { state: "saving" };
    saving = true;
    let ended = () => {};
    if (ids) idWrite = new Promise<void>((resolve) => (ended = resolve));
    const sending = { written: false };
    try {
      return await work(sending);
    } catch (error) {
      const state = error instanceof Stop ? error.state : "failed";
      return { state, ...(sending.written && { written: true as const }) };
    } finally {
      saving = false;
      idWrite = undefined;
      ended();
    }
  }

  return {
    save,
    check,
    find,
    // A trade's twelve cells changed, given what the app showed of its row:
    // the row now holding its ID is written only if each cell still matches.
    edit: (id: string, shown: readonly Value[], next: readonly Value[]) =>
      locked((sending) => change(id, shown, next, sending)),
    // A trade's row emptied, A:L, on the same condition.
    empty: (id: string, shown: readonly Value[]) =>
      locked((sending) => change(id, shown, "empty", sending)),
    fill: (name: string, blanks: readonly Blank[]) =>
      locked((sending) => fillIn(name, blanks, sending)),
    // Every trade row typed without an ID given one.
    fillIds: () => locked(giveIds, true),
    // Each row but the first sharing an ID given a new one (#171).
    // `shown` is the trades as the app read them.
    splitIds: (shown: readonly (readonly Value[])[]) =>
      locked((sending) => separate(shown, sending), true),
    // Row `index` of a name the app writes, other than the trades, changed
    // given what the app read of it: written only if each cell still matches.
    update: (
      name: string,
      index: number,
      shown: readonly Value[],
      next: readonly Value[],
    ) => locked((sending) => rewrite(name, index, shown, next, sending)),
    // A code's typed price, `null` to clear it, with `day` (the sheet's today)
    // beside it, given what the app showed of the code's row (#174).
    price: (
      code: string,
      shown: PriceShown,
      price: number | null,
      day: number,
    ) => locked((sending) => typePrice(code, shown, price, day, sending)),
    // The rates Google gave (#175), each on the row of its currency in the
    // currency table, with `day` (the sheet's today) beside them.
    rates: (rows: readonly RateRow[], day: number) =>
      locked((sending) => keepRates(rows, day, sending)),
  };
}
