// The one module that writes cells (#168): every later write goes through it.
// The rules a write is made by, then `openWriter`, which saves a new trade.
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
import contract from "../contract.json" with { type: "json" };
import { Busy, type Clock, type Fetch, realClock, send } from "./request";
import { GATE, type Value, versionOf } from "./sheets";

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
// Column B, the hidden Order: the first version leaves it empty (#168).
const ORDER_COLUMN = 1;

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

// The IDs of the trade rows read, in upper case, for `newId`.
export function takenIds(rows: readonly RawRow[]): Set<string> {
  const taken = new Set<string>();
  for (const row of rows) {
    const cell = row[ID_COLUMN];
    if (typeof cell === "string" && cell !== "") taken.add(cell.toUpperCase());
  }
  return taken;
}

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
  const title = `'${block.title.replaceAll("'", "''")}'`;
  const first = letters(block.startColumnIndex);
  const last = letters(block.endColumnIndex - 1);
  return `${title}!${first}${row}:${last}${row}`;
}

const API = "https://sheets.googleapis.com/v4/spreadsheets/";
const TRADES = "owl_trades";
// Rows tried before a save stops, the trade kept (#168, step 4).
const TRIES = 3;

type Trouble = "signedOut" | "busy" | "unreachable" | "failed";

export type Saved =
  // On the block's row `index`, after `retries` rows another write took.
  | { state: "saved"; id: string; index: number; retries: number }
  // Another write took each of three rows: nothing of this trade is saved.
  | { state: "lost"; id: string }
  // The block has no blank row: nothing written (#183 grows it).
  | { state: "full" }
  // Another contract version, or none (`sheet` absent): nothing written.
  | { state: "other"; sheet?: number; app: number }
  // A save is still running on this device: nothing written.
  | { state: "saving" }
  // With `id` once an update was sent: it may have landed unseen, so a retry
  // looks for this ID before writing (#168, step 6).
  | { state: Trouble; id?: string };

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

  // The cells of each range, unformatted, an error left as Google gives it.
  async function cells(ranges: Partial<Grid>[]): Promise<unknown[][][]> {
    const fields = "valueRanges(dataFilters,valueRange.values)";
    const answer = await ask(
      `${base}/values:batchGetByDataFilter?fields=${encodeURIComponent(fields)}`,
      {
        method: "POST",
        body: JSON.stringify({
          dataFilters: ranges.map((gridRange) => ({ gridRange })),
          majorDimension: "ROWS",
          valueRenderOption: "UNFORMATTED_VALUE",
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

  // Where the trades and the version are, with the trades' sheet title.
  async function locate() {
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
    const trades = named.get(TRADES);
    const title = trades && titles.get(trades.sheetId);
    return { version: named.get(GATE[0]), trades, title };
  }

  // A new trade, its twelve cells as the save screen gives them: the ID and
  // the Order are this module's (#168, steps 1 to 4).
  async function place(
    trade: readonly Value[],
    sending: { id: string },
  ): Promise<Saved> {
    const { version, trades, title } = await locate();
    if (!version) return { state: "other", app: contract.version };
    if (!trades || title === undefined) return { state: "failed" };
    if (trade.length !== trades.endColumnIndex - trades.startColumnIndex) {
      throw new Error("a trade fills each of the block's columns");
    }
    const size = trades.endRowIndex - trades.startRowIndex;
    const { endRowIndex: _, ...open } = trades;
    const skip = new Set<number>();
    let made = "";
    for (let tries = 0; tries < TRIES; tries++) {
      // A fresh read each time: the version, then every row to the sheet's
      // end, so the ID differs from one typed below the block too. Unlike the
      // read module, no refusal is kept: every save checks the version again.
      const [gate, rows = []] = await cells([version, open]);
      const sheet = versionOf(gate?.[0]?.[0]);
      if (sheet !== contract.version) {
        return {
          state: "other",
          ...(typeof sheet === "number" && { sheet }),
          app: contract.version,
        };
      }
      const taken = takenIds(rows);
      if (made === "" || taken.has(made.toUpperCase())) {
        made = newId(taken, clock.random);
      }
      const index = topBlank(rows, size, skip);
      if (index === undefined) return { state: "full" };
      const row = trade.map((value, c) =>
        c === ID_COLUMN ? made : c === ORDER_COLUMN ? "" : sent(value),
      );
      const address = rowAddress({ ...trades, title }, index);
      sending.id = made;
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
      // Read back: this ID and the other cells as sent, or another write won.
      const at = trades.startRowIndex + index;
      const [back = []] = await cells([
        { ...trades, startRowIndex: at, endRowIndex: at + 1 },
      ]);
      const got = back[0] ?? [];
      if (row.every((cell, c) => (got[c] ?? "") === cell)) {
        return { state: "saved", id: made, index, retries: tries };
      }
      skip.add(index);
    }
    return { state: "lost", id: made };
  }

  async function save(trade: readonly Value[]): Promise<Saved> {
    if (saving) return { state: "saving" };
    saving = true;
    // The ID of this save once an update carrying it was sent.
    const sending = { id: "" };
    try {
      return await place(trade, sending);
    } catch (error) {
      const state = error instanceof Stop ? error.state : "failed";
      return { state, ...(sending.id !== "" && { id: sending.id }) };
    } finally {
      saving = false;
    }
  }

  return { save };
}
