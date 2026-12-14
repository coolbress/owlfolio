// How the module that writes cells talks to Google (#168): one request, the
// cells of some ranges, where a name is, the version read fresh, a row put or
// read again. Opened once per sheet by `openWriter`, which keeps the lock.
// Moved out of write.ts as it was; what the functions closed over comes in
// through `openSheet`'s arguments.
import contract from "../contract.json" with { type: "json" };
import { Busy, type Clock, type Fetch, send } from "./request";
import { GATE, versionOf } from "./sheets";
import type { Other, Trouble } from "./writeTypes";

const API = "https://sheets.googleapis.com/v4/spreadsheets/";
export const TRADES = "owl_trades";

const INDEXES = [
  "sheetId",
  "startRowIndex",
  "endRowIndex",
  "startColumnIndex",
  "endColumnIndex",
] as const;
export type Grid = Record<(typeof INDEXES)[number], number>;

// Google leaves a zero index out of its JSON.
export const grid = (range: Partial<Grid> = {}) =>
  Object.fromEntries(INDEXES.map((k) => [k, range[k] ?? 0])) as Grid;

// A range's answer is matched by where it starts: Google does not promise
// the order asked, and may echo an open range with its last row filled in.
const start = ({ sheetId, startRowIndex, startColumnIndex }: Partial<Grid>) =>
  `${sheetId ?? 0}:${startRowIndex ?? 0}:${startColumnIndex ?? 0}`;

export const width = (block: Grid) =>
  block.endColumnIndex - block.startColumnIndex;

// Ends a save with the trouble it met.
export class Stop {
  constructor(readonly state: Trouble) {}
}

export function openSheet(
  id: string,
  token: () => string | undefined,
  fetcher: Fetch,
  clock: Clock,
) {
  const base = API + encodeURIComponent(id);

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

  return {
    base,
    ask,
    cells,
    located,
    locate,
    freshAll,
    fresh,
    rowAt,
    readTrades,
  };
}
