import { readdirSync, readFileSync } from "node:fs";
import { expect, test } from "vitest";
import contract from "../contract.json" with { type: "json" };
import { HOME_NAMES, readHome } from "./homeFigures";
import type { Clock } from "./request";
import { openSheet, SPLIT_ROWS } from "./sheets";
import { TRADE_NAMES } from "./trades";

type Range = {
  sheetId: number;
  startRowIndex: number;
  endRowIndex?: number;
  startColumnIndex: number;
  endColumnIndex: number;
};

// Google leaves a zero index out of its JSON.
const bare = (range: Range) =>
  Object.fromEntries(Object.entries(range).filter(([, index]) => index !== 0));

// A fake Sheets API: named ranges over sparse cells, answering as Google does
// (zero indexes, empty lists, trailing empty rows and cells left out). It
// counts what it is asked, and keeps each request's sign-in.
class FakeSheets {
  names = new Map<string, Range>();
  cells = new Map<string, unknown>(); // "sheet:row:col"
  rows = 1000;
  statuses: number[] = []; // answers before the real one
  located = 0;
  valueRequests: { dataFilters: { gridRange: Range }[] }[] = [];
  signIns: (string | null)[] = [];
  // Echo an open range with its last row filled in: the API reference does not
  // say which Google does.
  echoEnd = false;

  name(name: string, range: Range, rows: unknown[][] = []) {
    this.names.set(name, range);
    rows.forEach((row, r) => {
      row.forEach((cell, c) => {
        const at = `${range.sheetId}:${range.startRowIndex + r}:${range.startColumnIndex + c}`;
        this.cells.set(at, cell);
      });
    });
  }

  fetch = async (url: string, init: RequestInit): Promise<Response> => {
    this.signIns.push(new Headers(init.headers).get("Authorization"));
    const status = this.statuses.shift();
    if (status) return new Response("{}", { status });
    if (!url.includes("/values:")) {
      this.located++;
      const namedRanges = [...this.names].map(([name, range]) => ({
        name,
        range: bare(range),
      }));
      const sheets = [0, 1].map((sheetId) => ({
        properties: {
          ...(sheetId !== 0 && { sheetId }),
          gridProperties: { rowCount: this.rows },
        },
      }));
      return Response.json({
        ...(namedRanges.length > 0 && { namedRanges }),
        sheets,
      });
    }
    const body = JSON.parse(String(init.body));
    this.valueRequests.push(body);
    // A row with no cell is answered without looking at its columns: cell by
    // cell, the tens of thousands of empty rows of the split tests run past a
    // test's time limit on a busy machine (#248).
    const filled = new Set(
      [...this.cells.keys()].map((at) => at.slice(0, at.lastIndexOf(":"))),
    );
    const valueRanges = body.dataFilters.map(
      ({ gridRange: g }: { gridRange: Range }) => {
        const values: unknown[][] = [];
        for (let r = g.startRowIndex; r < (g.endRowIndex ?? this.rows); r++) {
          const row: unknown[] = [];
          if (!filled.has(`${g.sheetId}:${r}`)) {
            values.push(row);
            continue;
          }
          for (let c = g.startColumnIndex; c < g.endColumnIndex; c++) {
            row.push(this.cells.get(`${g.sheetId}:${r}:${c}`) ?? "");
          }
          while (row.length > 0 && row[row.length - 1] === "") row.pop();
          values.push(row);
        }
        while (values.length > 0 && values[values.length - 1]?.length === 0) {
          values.pop();
        }
        return {
          dataFilters: [
            {
              gridRange: bare(
                this.echoEnd ? { endRowIndex: this.rows, ...g } : g,
              ),
            },
          ],
          valueRange: values.length > 0 ? { values } : {},
        };
      },
    );
    // Not in the order asked: nothing promises it.
    return Response.json({ valueRanges: valueRanges.reverse() });
  };
}

const one = (sheetId: number, row: number, col = 0): Range => ({
  sheetId,
  startRowIndex: row,
  endRowIndex: row + 1,
  startColumnIndex: col,
  endColumnIndex: col + 1,
});

const TRADES: Range = {
  sheetId: 1,
  startRowIndex: 4,
  endRowIndex: 1004,
  startColumnIndex: 0,
  endColumnIndex: 12,
};

function sheet(version: number = contract.version) {
  const fake = new FakeSheets();
  fake.name("owl_contract_version", one(0, 0), [[version]]);
  fake.name("owl_language", one(0, 1), [["ko"]]);
  fake.name("owl_base_currency", one(0, 2), [["KRW"]]);
  fake.name("owl_total_assets", one(0, 3), [[1234.5]]);
  fake.name("owl_first_day", one(0, 4), [[46000]]);
  fake.name("owl_verdict_cash", one(0, 5), [[1]]);
  fake.name("owl_xirr", one(0, 6), [["#N/A"]]);
  fake.name("owl_trades", TRADES);
  return fake;
}

function clock() {
  const waits: number[] = [];
  const fake: Clock = {
    sleep: async (ms) => {
      waits.push(ms);
    },
    random: () => 0.5,
  };
  return { waits, fake };
}

const open = (fake: FakeSheets, c = clock().fake) =>
  openSheet("sheet-id", () => "token", fake.fetch, c);

test("one named-ranges request a run, one values request a refresh", async () => {
  const fake = sheet();
  const reader = open(fake);
  await reader.read(["owl_total_assets", "owl_first_day", "owl_trades"]);
  await reader.read(["owl_total_assets"]);
  expect(fake.located).toBe(1);
  expect(fake.valueRequests).toHaveLength(2);
});

test("the values request is built from the named ranges, the gate first", async () => {
  const fake = sheet();
  await open(fake).read(["owl_total_assets"]);
  const ranges = fake.valueRequests[0]?.dataFilters.map((f) => f.gridRange);
  expect(ranges).toEqual([one(0, 0), one(0, 1), one(0, 2), one(0, 3)]);
});

test("values come unformatted: day numbers, numbers, codes; #N/A is no value", async () => {
  const fake = sheet();
  const read = await open(fake).read([
    "owl_total_assets",
    "owl_first_day",
    "owl_verdict_cash",
    "owl_xirr",
  ]);
  expect(fake.valueRequests[0]).toMatchObject({
    valueRenderOption: "UNFORMATTED_VALUE",
    dateTimeRenderOption: "SERIAL_NUMBER",
  });
  expect(read).toEqual({
    state: "read",
    values: {
      owl_contract_version: [[contract.version]],
      owl_language: [["ko"]],
      owl_base_currency: [["KRW"]],
      owl_total_assets: [[1234.5]],
      owl_first_day: [[46000]],
      owl_verdict_cash: [[1]],
      owl_xirr: [[null]],
    },
  });
});

test("a name the sheet lacks is missing, and the others are read", async () => {
  const fake = sheet();
  fake.names.delete("owl_total_assets");
  const read = await open(fake).read(["owl_total_assets", "owl_first_day"]);
  expect(read).toMatchObject({
    state: "read",
    values: { owl_total_assets: "missing", owl_first_day: [[46000]] },
  });
});

test("a name keeps its rows when Google leaves its empty end out", async () => {
  const fake = sheet();
  const holdings = {
    ...TRADES,
    sheetId: 0,
    startRowIndex: 10,
    endRowIndex: 1010,
  };
  fake.name("owl_holdings", holdings, [["AAPL", "", 3]]);
  const read = await open(fake).read(["owl_holdings"]);
  const rows = read.state === "read" ? read.values.owl_holdings : [];
  expect(rows).toHaveLength(1000);
  expect(rows?.[0]).toEqual(["AAPL", null, 3]);
  expect(rows?.[999]).toEqual([]);
});

test("trades typed below the name's 1,000 rows are read; trailing empty rows are not", async () => {
  const fake = sheet();
  fake.rows = 2000;
  const typed = Array.from({ length: 1500 }, (_, i) => [46000 + i, "", "Main"]);
  fake.name("owl_trades", TRADES, typed);
  const read = await open(fake).read(["owl_trades"]);
  const trades = read.state === "read" ? read.values.owl_trades : [];
  expect(trades).toHaveLength(1500);
  expect(trades?.[1499]).toEqual([47499, null, "Main"]);
  // To the sheet's end: no last row given.
  const asked = fake.valueRequests[0]?.dataFilters.at(-1)?.gridRange;
  expect(asked).toMatchObject({ sheetId: 1, startRowIndex: 4 });
  expect(asked?.endRowIndex).toBeUndefined();
});

test("no trades at all are no rows", async () => {
  const read = await open(sheet()).read(["owl_trades"]);
  expect(read).toMatchObject({ values: { owl_trades: [] } });
});

// Home through the read (#324): an empty first trade day with trade rows the
// totals leave out is not "no trades"; with no trade rows, it is.
test("Home's 'no trades' comes from the trade rows the read gives", async () => {
  const leftOut = [46000, null, "Main", "t1", "Buy", "AAPL", "USD", null, 360];
  const home = async (rows: unknown[][]) => {
    const fake = sheet();
    fake.name("owl_first_day", one(0, 4), [[""]]);
    fake.name("owl_warning", one(0, 7), [["1개 행이 빠졌습니다."]]);
    fake.name("owl_trades", TRADES, rows);
    const read = await open(fake).read([...HOME_NAMES, ...TRADE_NAMES]);
    if (read.state !== "read") throw new Error(read.state);
    return readHome(read.values);
  };
  expect(await home([leftOut])).toMatchObject({
    empty: false,
    dataWarning: "1개 행이 빠졌습니다.",
  });
  expect(await home([])).toMatchObject({ empty: true });
});

test("trades on the first sheet, split, echoed with their last row filled in", async () => {
  const fake = sheet();
  fake.echoEnd = true;
  const trades0 = { ...TRADES, sheetId: 0, startRowIndex: 20 };
  fake.rows = 20 + SPLIT_ROWS * 2;
  fake.name("owl_trades", trades0, [["first"]]);
  fake.cells.set(`0:${20 + SPLIT_ROWS}:0`, "edge"); // the second part's first row
  fake.cells.set(`0:${fake.rows - 1}:0`, "last");
  const read = await open(fake).read(["owl_trades"]);
  const trades = read.state === "read" ? read.values.owl_trades : [];
  expect(trades).toHaveLength(SPLIT_ROWS * 2);
  expect(trades?.[0]).toEqual(["first"]);
  expect(trades?.[SPLIT_ROWS]).toEqual(["edge"]);
  expect(trades?.at(-1)).toEqual(["last"]);
  // Split by the first sheet's rows, though Google leaves its ID 0 out.
  expect(fake.valueRequests[0]?.dataFilters).toHaveLength(3 + 2);
});

test("above the threshold the trades are two or three ranges of one request", async () => {
  for (const [rows, parts] of [
    [SPLIT_ROWS, 1],
    [SPLIT_ROWS + 1, 2],
    [SPLIT_ROWS * 3, 3],
    [SPLIT_ROWS * 5, 3],
  ] as const) {
    const fake = sheet();
    fake.rows = TRADES.startRowIndex + rows;
    // Every row empty but the last: a part's empty end, left out by Google,
    // keeps the later parts' rows in place.
    fake.cells.set(`1:${fake.rows - 1}:0`, "last");
    const read = await open(fake).read(["owl_trades"]);
    const trades = read.state === "read" ? read.values.owl_trades : [];
    expect(fake.valueRequests).toHaveLength(1);
    expect(fake.valueRequests[0]?.dataFilters).toHaveLength(3 + parts);
    expect(trades).toHaveLength(rows);
    expect(trades?.at(-1)).toEqual(["last"]);
  }
});

test.each([
  // Rows, then each range's first row and last row + 1 (the last one open).
  [20_000, [[4, 10_004], [10_004]]],
  [20_001, [[4, 6_671], [6_671, 13_338], [13_338]]],
  [25_000, [[4, 8_338], [8_338, 16_672], [16_672]]],
] as const)(
  "%i trade rows: ranges meet with no row skipped or read twice",
  async (rows, edges) => {
    const fake = sheet();
    fake.rows = TRADES.startRowIndex + rows;
    // Each range's first and last row holds its own row number.
    for (const [start, end] of edges) {
      fake.cells.set(`1:${start}:0`, start);
      const last = (end ?? fake.rows) - 1;
      fake.cells.set(`1:${last}:0`, last);
    }
    const read = await open(fake).read(["owl_trades"]);
    const asked = fake.valueRequests[0]?.dataFilters.slice(3);
    expect(asked?.map((f) => f.gridRange.startRowIndex)).toEqual(
      edges.map(([start]) => start),
    );
    expect(asked?.map((f) => f.gridRange.endRowIndex)).toEqual(
      edges.map(([, end]) => end),
    );
    const trades = read.state === "read" ? read.values.owl_trades : [];
    expect(trades).toHaveLength(rows);
    // A sheet row r is trade r - 4, wherever its range starts.
    for (const [start, end] of edges) {
      const last = (end ?? fake.rows) - 1;
      expect(trades?.[start - TRADES.startRowIndex]).toEqual([start]);
      expect(trades?.[last - TRADES.startRowIndex]).toEqual([last]);
    }
  },
);

test("a 403 or a 404 on either request is unreachable; a 500 fails", async () => {
  for (const status of [403, 404]) {
    const fake = sheet();
    fake.statuses = [status]; // the names request
    const reader = open(fake);
    expect(await reader.read([])).toEqual({ state: "unreachable" });
    await reader.read([]);
    fake.statuses = [status]; // the values request
    expect(await reader.read([])).toEqual({ state: "unreachable" });
  }
  const fake = sheet();
  fake.statuses = [500];
  expect(await open(fake).read([])).toEqual({ state: "failed" });
});

test("a version cell holding an error such as #REF! is no version", async () => {
  const fake = sheet();
  fake.cells.set("0:0:0", "#REF!");
  expect(await open(fake).read([])).toEqual({
    state: "other",
    app: contract.version,
  });
});

test("a version written as text of digits is that number", async () => {
  const same = sheet();
  same.cells.set("0:0:0", String(contract.version));
  const read = await open(same).read([]);
  expect(read).toMatchObject({ state: "read" });
  if (read.state === "read") {
    expect(read.values.owl_contract_version).toEqual([[contract.version]]);
  }
  const older = sheet();
  older.cells.set("0:0:0", String(contract.version - 1));
  expect(await open(older).read([])).toEqual({
    state: "other",
    sheet: contract.version - 1,
    app: contract.version,
  });
});

test.each([" 8", "8.0", "v8", "8 "])(
  "a version written as other text (%j) is no version",
  async (text) => {
    const fake = sheet();
    fake.cells.set("0:0:0", text);
    expect(await open(fake).read([])).toEqual({
      state: "other",
      app: contract.version,
    });
  },
);

test("both requests take the 429 rule; a refusal fails the read", async () => {
  const { waits, fake: c } = clock();
  const fake = sheet();
  fake.statuses = [429]; // the names request
  const reader = open(fake, c);
  expect((await reader.read([])).state).toBe("read");
  fake.statuses = [429, 429]; // the values request
  expect((await reader.read([])).state).toBe("read");
  expect(waits).toHaveLength(3);
  fake.statuses = [500];
  expect(await reader.read([])).toEqual({ state: "failed" });
  expect(fake.located).toBe(1);
});

test("a failed names request is asked again on the next read", async () => {
  const fake = sheet();
  fake.statuses = [500];
  const reader = open(fake);
  expect(await reader.read([])).toEqual({ state: "failed" });
  expect((await reader.read([])).state).toBe("read");
  expect(fake.located).toBe(1);
});

test("an empty range, whose answer has no values, is a name with no value", async () => {
  const fake = sheet();
  fake.cells.delete("0:3:0"); // owl_total_assets
  const read = await open(fake).read(["owl_total_assets"]);
  expect(read).toMatchObject({ values: { owl_total_assets: [[]] } });
});

test("every request carries the sign-in's token", async () => {
  const fake = sheet();
  await open(fake).read([]);
  expect(fake.signIns).toEqual(["Bearer token", "Bearer token"]);
});

test.each([[contract.version - 1], [contract.version + 1]])(
  "a sheet of version %i is refused, and nothing more is asked",
  async (version) => {
    const fake = sheet(version);
    const reader = open(fake);
    const other = { state: "other", sheet: version, app: contract.version };
    expect(await reader.read(["owl_total_assets"])).toEqual(other);
    expect(await reader.read(["owl_total_assets"])).toEqual(other);
    expect(fake.signIns).toHaveLength(2);
  },
);

test("a sheet with no version, or no named ranges, is refused at once", async () => {
  const other = { state: "other", app: contract.version };
  // An empty version cell, a version as text not of digits, no version name.
  for (const unversioned of [
    (fake: FakeSheets) => fake.cells.delete("0:0:0"),
    (fake: FakeSheets) => fake.cells.set("0:0:0", `v${contract.version}`),
    (fake: FakeSheets) => fake.names.delete("owl_contract_version"),
  ]) {
    const fake = sheet();
    unversioned(fake);
    const reader = open(fake);
    expect(await reader.read([])).toEqual(other);
    const asked = fake.signIns.length;
    expect(await reader.read([])).toEqual(other);
    expect(fake.signIns).toHaveLength(asked);
  }
  // No version name: not even the values request.
  const unnamed = sheet();
  unnamed.names.delete("owl_contract_version");
  await open(unnamed).read([]);
  expect(unnamed.valueRequests).toHaveLength(0);
  // A good answer with no named ranges is kept for the run.
  const none = new FakeSheets();
  const reader = open(none);
  expect(await reader.read(["owl_total_assets"])).toEqual(other);
  expect(await reader.read(["owl_total_assets"])).toEqual(other);
  expect(none.signIns).toHaveLength(1);
});

test("a 401 on either request is signed out; with no token nothing is asked", async () => {
  const fake = sheet();
  fake.statuses = [401];
  const reader = open(fake);
  expect(await reader.read([])).toEqual({ state: "signedOut" });
  expect((await reader.read([])).state).toBe("read");
  fake.statuses = [401];
  expect(await reader.read([])).toEqual({ state: "signedOut" });
  const quiet = sheet();
  const signedOut = openSheet("sheet-id", () => undefined, quiet.fetch);
  expect(await signedOut.read([])).toEqual({ state: "signedOut" });
  expect(quiet.signIns).toEqual([]);
});

test("five 429s on either request are busy", async () => {
  const fake = sheet();
  fake.statuses = [429, 429, 429, 429, 429]; // the names request
  const reader = open(fake);
  expect(await reader.read([])).toEqual({ state: "busy" });
  await reader.read([]);
  fake.statuses = [429, 429, 429, 429, 429]; // the values request
  expect(await reader.read([])).toEqual({ state: "busy" });
});

test("no sheet title or cell address in the app's own code", () => {
  const files = readdirSync("src", { recursive: true, withFileTypes: true });
  const code = files.filter((f) => f.isFile() && !/\.test\./.test(f.name));
  expect(code.map((f) => f.name)).toContain("sheets.ts");
  for (const file of code) {
    const source = readFileSync(`${file.parentPath}/${file.name}`, "utf8");
    // A range such as A5:E204, an address after a sheet, a template's title.
    expect(source).not.toMatch(/\b\$?[A-Z]{1,3}\$?\d+:\$?[A-Z]{1,3}\$?\d+\b/);
    expect(source).not.toMatch(/!\$?[A-Z]{1,3}\$?\d/);
    expect(source).not.toMatch(/앱 계약|App contract|range=|A1/);
  }
});
