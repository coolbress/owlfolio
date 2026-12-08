import { readdirSync, readFileSync } from "node:fs";
import { expect, test } from "vitest";
import contract from "../contract.json" with { type: "json" };
import type { Clock } from "./request";
import { openSheet } from "./sheets";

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
// (zero indexes, trailing empty rows and cells left out). It counts what it is
// asked.
class FakeSheets {
  names = new Map<string, Range>();
  cells = new Map<string, unknown>(); // "sheet:row:col"
  rows = 1000;
  statuses: number[] = []; // answers before the real one
  located = 0;
  valueRequests: { dataFilters: { gridRange: Range }[] }[] = [];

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
    const status = this.statuses.shift();
    if (status) return new Response("{}", { status });
    if (!url.includes("/values:")) {
      this.located++;
      const namedRanges = [...this.names].map(([name, range]) => ({
        name,
        range: bare(range),
      }));
      const sheets = [0, 1].map((sheetId) => ({
        properties: { sheetId, gridProperties: { rowCount: this.rows } },
      }));
      return Response.json({ namedRanges, sheets });
    }
    const body = JSON.parse(String(init.body));
    this.valueRequests.push(body);
    const valueRanges = body.dataFilters.map(
      ({ gridRange: g }: { gridRange: Range }) => {
        const values: unknown[][] = [];
        for (let r = g.startRowIndex; r < (g.endRowIndex ?? this.rows); r++) {
          const row: unknown[] = [];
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
          dataFilters: [{ gridRange: bare(g) }],
          valueRange: { values },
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
  fake.name("owl_trades", TRADES, [[46000, "", "Main"]]);
  const read = await open(fake).read(["owl_trades"]);
  const trades = read.state === "read" ? read.values.owl_trades : [];
  expect(trades).toHaveLength(1000);
  expect(trades?.[0]).toEqual([46000, null, "Main"]);
  expect(trades?.[999]).toEqual([]);
});

test.each([[contract.version - 1], [contract.version + 1]])(
  "a sheet of version %i is refused, and nothing more is asked",
  async (version) => {
    const fake = sheet(version);
    const reader = open(fake);
    const other = { state: "other", sheet: version, app: contract.version };
    expect(await reader.read(["owl_total_assets"])).toEqual(other);
    expect(await reader.read(["owl_total_assets"])).toEqual(other);
    expect(fake.located + fake.valueRequests.length).toBe(2);
  },
);

test("the reader's requests take the 429 rule; five in a row are busy", async () => {
  const { waits, fake: c } = clock();
  const fake = sheet();
  fake.statuses = [429, 429];
  expect((await open(fake, c).read([])).state).toBe("read");
  expect(waits).toHaveLength(2);
  fake.statuses = [429, 429, 429, 429, 429];
  expect(await open(fake, c).read([])).toEqual({ state: "busy" });
});

test("a 401 is signed out; another refusal fails", async () => {
  const fake = sheet();
  fake.statuses = [401];
  expect(await open(fake).read([])).toEqual({ state: "signedOut" });
  fake.statuses = [500];
  expect(await open(fake).read([])).toEqual({ state: "failed" });
});

test("the values request takes the same rule as the names request", async () => {
  const { waits, fake: c } = clock();
  const fake = sheet();
  const reader = open(fake, c);
  await reader.read([]); // the names are found
  fake.statuses = [429, 429, 429, 429, 429];
  expect(await reader.read([])).toEqual({ state: "busy" });
  expect(waits).toHaveLength(4);
  fake.statuses = [401];
  expect(await reader.read([])).toEqual({ state: "signedOut" });
  expect(fake.located).toBe(1);
});

test("with no token nothing is asked", async () => {
  const fake = sheet();
  const reader = openSheet("sheet-id", () => undefined, fake.fetch);
  expect(await reader.read([])).toEqual({ state: "signedOut" });
  expect(fake.located + fake.valueRequests.length).toBe(0);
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
