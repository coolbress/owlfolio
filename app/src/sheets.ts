// Reads a spreadsheet by the contract's names (#164). No sheet title or cell
// address is written here: each range comes from the sheet's own named ranges.
import contract from "../contract.json" with { type: "json" };
import { Busy, type Clock, type Fetch, realClock, send } from "./request";

const API = "https://sheets.googleapis.com/v4/spreadsheets/";

// Past this many trade rows the trades are asked for in two or three ranges of
// the same request. Decided 2026-12-08: #157's default until its experiment 6
// is measured. A wrong value costs speed, not correctness.
export const SPLIT_ROWS = 10_000;

// Decided 2026-12-06: read from its first row to the sheet's end, not to the
// name's last row, so a trade typed below the name is a trade.
const TRADES = "owl_trades";

// Read first, in every request: the version gates the rest.
export const GATE = [
  "owl_contract_version",
  "owl_language",
  "owl_base_currency",
] as const;

// A cell's value: `null` is no value, an empty cell or an error such as `#N/A`.
export type Value = string | number | boolean | null;

export type Read =
  // A name the sheet lacks is `missing`; the screen leaves that figure out.
  | { state: "read"; values: Record<string, Value[][] | "missing"> }
  // Another contract version, or none (`sheet` absent): nothing more is asked
  // of that sheet in this run, and nothing is written to it.
  | { state: "other"; sheet?: number; app: number }
  // A 401, or no token: the screen keeps the last values.
  | { state: "signedOut" }
  // Five 429s in a row (request.ts).
  | { state: "busy" }
  // A 403 or a 404: the sheet is gone or no longer this app's to open, so
  // trying again now does not help.
  | { state: "unreachable" }
  | { state: "failed" };

type GridRange = {
  sheetId: number;
  startRowIndex: number;
  endRowIndex?: number;
  startColumnIndex: number;
  endColumnIndex: number;
};

type Located = {
  ranges: Map<string, Required<GridRange>>;
  rows: Map<number, number>; // each sheet's rows, by its ID
};

// The trades' rows in one to three ranges, the last one open to the sheet's
// end, so a row added since the names were found is read too.
function tradeRanges(range: Required<GridRange>, sheetRows: number) {
  const rows = Math.max(sheetRows - range.startRowIndex, 1);
  const parts = Math.min(3, Math.ceil(rows / SPLIT_ROWS));
  const size = Math.ceil(rows / parts);
  const { endRowIndex: _, ...open } = range;
  return Array.from({ length: parts }, (_, i): GridRange => {
    const startRowIndex = range.startRowIndex + i * size;
    return i + 1 === parts
      ? { ...open, startRowIndex }
      : { ...open, startRowIndex, endRowIndex: startRowIndex + size };
  });
}

const empty = (row: Value[]) => row.every((cell) => cell === null);

// What Sheets answers for a cell, unformatted.
const ERRORS = new Set([
  "#N/A",
  "#REF!",
  "#VALUE!",
  "#DIV/0!",
  "#NAME?",
  "#NUM!",
  "#NULL!",
  "#ERROR!",
]);

// A cell as read, unformatted, to what the screens show: the write module
// compares a fresh read with what the app showed through it.
export const value = (cell: unknown): Value =>
  cell === "" || (typeof cell === "string" && ERRORS.has(cell))
    ? null
    : (cell as Value);

// Google leaves a zero index out of its JSON.
const grid = (range: Partial<GridRange>): GridRange => ({
  sheetId: range.sheetId ?? 0,
  startRowIndex: range.startRowIndex ?? 0,
  ...(range.endRowIndex !== undefined && { endRowIndex: range.endRowIndex }),
  startColumnIndex: range.startColumnIndex ?? 0,
  endColumnIndex: range.endColumnIndex ?? 0,
});

const key = (range: Partial<GridRange>) => {
  const g = grid(range);
  return [
    g.sheetId,
    g.startRowIndex,
    g.endRowIndex ?? "",
    g.startColumnIndex,
    g.endColumnIndex,
  ].join(":");
};

// Decided 2026-12-08: a version typed as text of digits, such as '7, is that
// number; any other text is no version. The write module judges by it too.
export const versionOf = (cell: unknown) =>
  typeof cell === "string" && /^\d+$/.test(cell) ? Number(cell) : cell;

// Ends a read with the state it gives.
class Stop {
  constructor(readonly read: Read) {}
}

export function openSheet(
  id: string,
  token: () => string | undefined,
  fetcher: Fetch = (url, init) => fetch(url, init),
  clock: Clock = realClock,
) {
  const base = API + encodeURIComponent(id);
  let located: Located | undefined;
  // Decided 2026-12-08: a refusal, once seen, is kept for the run.
  let refused: Read | undefined;

  // Throws a `Stop` when Google gives no good answer.
  async function ask(url: string, init: RequestInit = {}) {
    const held = token();
    if (!held) throw new Stop({ state: "signedOut" });
    let response: Response;
    try {
      response = await send(
        fetcher,
        url,
        { ...init, headers: { Authorization: `Bearer ${held}` } },
        clock,
      );
    } catch (error) {
      throw new Stop({ state: error instanceof Busy ? "busy" : "failed" });
    }
    if (response.status === 401) throw new Stop({ state: "signedOut" });
    if (response.status === 403 || response.status === 404) {
      throw new Stop({ state: "unreachable" });
    }
    if (!response.ok) throw new Stop({ state: "failed" });
    return response.json();
  }

  function refuse(sheet: unknown): Read {
    refused = {
      state: "other",
      ...(typeof sheet === "number" && { sheet }),
      app: contract.version,
    };
    return refused;
  }

  // Where each name is: once per run, kept only when the answer is good.
  async function locate(): Promise<Located> {
    if (located) return located;
    const fields =
      "namedRanges(name,range),sheets.properties(sheetId,gridProperties.rowCount)";
    const answer = await ask(`${base}?fields=${encodeURIComponent(fields)}`);
    const ranges = new Map<string, Required<GridRange>>();
    for (const { name, range } of answer.namedRanges ?? []) {
      ranges.set(name, grid(range) as Required<GridRange>);
    }
    const rows = new Map<number, number>();
    for (const { properties } of answer.sheets ?? []) {
      const count = properties?.gridProperties?.rowCount;
      if (count !== undefined) rows.set(properties.sheetId ?? 0, count);
    }
    located = { ranges, rows };
    return located;
  }

  // The names given, and the gate's, in one values request.
  async function read(names: readonly string[]): Promise<Read> {
    if (refused) return refused;
    try {
      const { ranges, rows } = await locate();
      // No version name, as in a sheet with no named ranges: not a sheet this
      // app can read, whatever else it holds.
      if (!ranges.has(GATE[0])) return refuse(undefined);
      const wanted = [...new Set([...GATE, ...names])];
      // Each name's ranges: none when the sheet lacks it.
      const asked = wanted.map((name): GridRange[] => {
        const range = ranges.get(name);
        if (!range) return [];
        if (name !== TRADES) return [range];
        const sheetRows = rows.get(range.sheetId) ?? range.endRowIndex;
        return tradeRanges(range, sheetRows);
      });
      const answer = await ask(
        `${base}/values:batchGetByDataFilter?fields=${encodeURIComponent("valueRanges(dataFilters,valueRange.values)")}`,
        {
          method: "POST",
          body: JSON.stringify({
            dataFilters: asked.flat().map((gridRange) => ({ gridRange })),
            majorDimension: "ROWS",
            valueRenderOption: "UNFORMATTED_VALUE",
            dateTimeRenderOption: "SERIAL_NUMBER",
          }),
        },
      );
      // Each answer by the range it matched: Google does not promise the
      // order asked. A range that matched nothing has no answer.
      const returned = new Map<string, unknown[][]>();
      for (const matched of answer.valueRanges ?? []) {
        for (const { gridRange } of matched.dataFilters ?? []) {
          const got = matched.valueRange?.values ?? [];
          returned.set(key(gridRange), got);
          // The trades' last range is asked open to the sheet's end; should
          // Google echo it with its last row filled in, it still matches.
          const { endRowIndex: _, ...open } = gridRange;
          if (!returned.has(key(open))) returned.set(key(open), got);
        }
      }
      const values: Record<string, Value[][] | "missing"> = {};
      wanted.forEach((name, i) => {
        const parts = asked[i] ?? [];
        if (parts.length === 0) {
          values[name] = "missing";
          return;
        }
        const read: Value[][] = [];
        for (const part of parts) {
          const got = returned.get(key(part)) ?? [];
          // Empty rows at a range's end are not returned: a name keeps its
          // rows, and a trades part keeps the next part's rows in place. A row
          // keeps only the cells returned: a cell past its end is no value too.
          const length =
            part.endRowIndex === undefined
              ? got.length
              : part.endRowIndex - part.startRowIndex;
          for (let r = 0; r < length; r++) read.push((got[r] ?? []).map(value));
        }
        // The trades end at their last row that is not empty.
        while (name === TRADES && read.length > 0 && empty(read.at(-1) ?? [])) {
          read.pop();
        }
        values[name] = read;
      });
      const sheet = versionOf((values[GATE[0]] as Value[][])[0]?.[0]);
      if (sheet !== contract.version) return refuse(sheet);
      values[GATE[0]] = [[sheet]];
      return { state: "read", values };
    } catch (error) {
      return error instanceof Stop ? error.read : { state: "failed" };
    }
  }

  return { read };
}
