import { readdirSync, readFileSync } from "node:fs";
import { afterEach, expect, test } from "vitest";
import contract from "../contract.json" with { type: "json" };
import { dayFromDate } from "./format";
import { CHECK_MS, CONFIRM_MS, openMissing } from "./missing";
import { saveTrade } from "./saveTrade";
import { type Read, type Value, value } from "./sheets";
import { openUnsaved } from "./unsaved";
import {
  missingIds,
  newId,
  openWriter,
  rowAddress,
  sent,
  takenIds,
  topBlank,
} from "./write";

const ID = /^t[0-9ABCDEFGHJKMNPQRSTVWXYZ]{8}$/;

// Hands out the values given, then 0.
const draws =
  (...values: number[]) =>
  () =>
    values.shift() ?? 0;

const trade = (id: Value): Value[] => [
  46000,
  null,
  null,
  id,
  "매수",
  "AAPL",
  "USD",
  1,
  100,
  null,
  null,
  null,
];

test("texts are sent as themselves, never read as a number or formula", () => {
  for (const text of ["005930", "421e24", "1/2", "=1+1"]) {
    expect(sent(text)).toBe(text);
  }
});

test("a number goes as a JSON number, never in a locale's form", () => {
  expect(sent(2.5)).toBe(2.5);
  // `2,5` is what a comma-decimal locale writes; JSON never does.
  expect(JSON.stringify([sent(2.5)])).toBe("[2.5]");
});

test("no value goes as an empty text, never null", () => {
  const row = trade(null).map(sent);
  expect(row).not.toContain(null);
  expect(row[1]).toBe("");
  expect(JSON.stringify(row)).not.toContain("null");
});

test("a number that is not finite is never sent", () => {
  expect(() => sent(Number.NaN)).toThrow();
  expect(() => sent(Number.POSITIVE_INFINITY)).toThrow();
});

afterEach(() => {
  delete process.env.TZ;
});

test.each(["Pacific/Kiritimati", "America/Adak"])(
  "2026-01-15 goes as the day number 46037 under %s",
  (zone) => {
    process.env.TZ = zone;
    expect(sent(dayFromDate({ year: 2026, month: 1, day: 15 }))).toBe(46037);
  },
);

test("an ID is t and 8 Crockford base32 characters", () => {
  for (let i = 0; i < 50; i++)
    expect(newId(new Set(), Math.random)).toMatch(ID);
  // The last character of the alphabet is reached, and nothing past it.
  expect(newId(new Set(), () => 0.999)).toBe("tZZZZZZZZ");
});

test("a new ID never repeats one read, case ignored", () => {
  const taken = takenIds([trade("taaaaaaaa"), trade(null), trade(7)]);
  expect([...taken]).toEqual(["TAAAAAAAA"]);
  // The first draw is tAAAAAAAA, taken; the next is drawn again.
  const random = draws(...Array(8).fill(10 / 32));
  expect(newId(taken, random)).toBe("t00000000");
});

test("the topmost blank row is taken, a gap between trades first", () => {
  // Rows as Google answers them: empty cells as "", trailing ones left out.
  const rows = [trade("t1"), [], trade("t3"), ["", ""]];
  expect(topBlank(rows, 1000)).toBe(1);
  expect(topBlank(rows, 1000, new Set([1]))).toBe(3);
  // Rows past the trades read are blank too.
  expect(topBlank([trade("t1")], 1000)).toBe(1);
});

test("a row holding only an error is not blank", () => {
  // `=#REF!+1` typed in the memo reads as `#REF!`, which the read module
  // shows as no value; it is still the person's cell.
  const rows = [["", "", "", "", "", "", "", "", "", "", "", "#REF!"], []];
  expect(topBlank(rows, 1000)).toBe(1);
  expect(topBlank([["#N/A"]], 1000)).toBe(1);
});

test("with every row of the block used there is no blank row", () => {
  const full = Array.from({ length: 3 }, (_, r) => trade(`t${r}`));
  expect(topBlank(full, 3)).toBeUndefined();
  // A blank row below the block is not the block's.
  expect(topBlank([...full, []], 3)).toBeUndefined();
});

test("a row's address is its sheet's quoted title and its cells", () => {
  const block = {
    title: "My 'trades'",
    startRowIndex: 4,
    startColumnIndex: 0,
    endColumnIndex: 12,
  };
  expect(rowAddress(block, 0)).toBe("'My ''trades'''!A5:L5");
  expect(rowAddress(block, 999)).toBe("'My ''trades'''!A1004:L1004");
  expect(
    rowAddress({ ...block, startColumnIndex: 25, endColumnIndex: 28 }, 0),
  ).toBe("'My ''trades'''!Z5:AB5");
});

// A fake Sheets API holding `owl_trades` (sheet 0, rows 5 on, A:L), the
// version (sheet 1), `owl_ticker_settings` (sheet 2, rows 4 to 203, A:E) and
// `owl_manual_price_dates` beside it (F, kept in `settings` as a sixth cell),
// answering as Google does: zero indexes and trailing empty cells and rows
// left out. It keeps every request, and stores what a `RAW` write sends
// unchanged.
class FakeSheets {
  version: unknown = contract.version;
  named = true; // whether the sheet has the version's name
  dated = true; // whether it has the typed price's date name (#154)
  size = 1000;
  rows: unknown[][] = [];
  settings: unknown[][] = [];
  requests: { url: string; method: string; body: string }[] = [];
  statuses: number[] = []; // answers given before the real one
  // Runs after an update lands, before the read-back: another writer.
  afterWrite?: (index: number) => void;
  // Runs after a batched write lands, before the read-back: another writer.
  afterBatch?: () => void;
  // Runs after the `n`th read of values is answered: another writer.
  afterRead?: (n: number) => void;
  reads = 0;
  // A trade row's ID cell holding a formula, by row: its text, read only when
  // formulas are asked for; `rows` holds what it shows.
  formulas = new Map<number, string>();
  // Any trade cell as formulas, by its name (`I5`): a formula's text, or ""
  // where a formula elsewhere fills it; `rows` holds what it shows.
  typedAs = new Map<string, string>();
  // A settings row as formulas, by row, read only when formulas are asked
  // for; `settings` holds what it shows.
  settingsFormulas = new Map<number, unknown[]>();
  // How a row insertion inside the block goes (#183): the sheet takes it, or
  // ignores it; and whether the trade checks' names stretch with the block.
  inserts = true;
  checksStretch = true;
  checkSize?: number;
  // The currency sheet's cells a `RAW` write set, by their names (`X6`), and
  // whether the sheet has the saved rates' day name (#130, #175).
  currencyCells = new Map<string, unknown>();
  rateDates = true;

  fetch = async (url: string, init: RequestInit): Promise<Response> => {
    const method = init.method ?? "GET";
    this.requests.push({ url, method, body: String(init.body ?? "") });
    const status = this.statuses.shift();
    if (status) return new Response("{}", { status });
    if (/\/spreadsheets\/[^/]+:batchUpdate/.test(url)) {
      for (const { insertDimension } of JSON.parse(String(init.body))
        .requests) {
        if (!insertDimension || !this.inserts) continue;
        const { startIndex, endIndex } = insertDimension.range;
        if (!this.checksStretch) this.checkSize ??= this.size;
        this.size += endIndex - startIndex;
        // The rows below the insertion move down; the ones above stay.
        this.rows.splice(
          startIndex - 4,
          0,
          ...Array.from({ length: endIndex - startIndex }, () => []),
        );
      }
      return Response.json({});
    }
    if (!url.includes("/values")) {
      const trades = { startRowIndex: 4, endRowIndex: 4 + this.size };
      const checks = {
        ...trades,
        endRowIndex: 4 + (this.checkSize ?? this.size),
      };
      const version = { sheetId: 1, startRowIndex: 2, endRowIndex: 3 };
      return Response.json({
        namedRanges: [
          { name: "owl_trades", range: { ...trades, endColumnIndex: 12 } },
          {
            name: "owl_trade_checks",
            range: { ...checks, startColumnIndex: 16, endColumnIndex: 17 },
          },
          {
            name: "owl_trade_check_levels",
            range: { ...checks, startColumnIndex: 18, endColumnIndex: 19 },
          },
          ...(this.named
            ? [{ name: "owl_contract_version", range: version }]
            : []),
          {
            name: "owl_ticker_settings",
            range: {
              sheetId: 2,
              startRowIndex: 3,
              endRowIndex: 203,
              endColumnIndex: 5,
            },
          },
          // The currency sheet (3): rows 5 to 16, the saved rate and its code
          // in X:Y, and the day in AC.
          {
            name: "owl_saved_rates",
            range: {
              sheetId: 3,
              startRowIndex: 4,
              endRowIndex: 16,
              startColumnIndex: 23,
              endColumnIndex: 25,
            },
          },
          ...(this.rateDates
            ? [
                {
                  name: "owl_saved_rate_dates",
                  range: {
                    sheetId: 3,
                    startRowIndex: 4,
                    endRowIndex: 16,
                    startColumnIndex: 28,
                    endColumnIndex: 29,
                  },
                },
              ]
            : []),
          ...(this.dated
            ? [
                {
                  name: "owl_manual_price_dates",
                  range: {
                    sheetId: 2,
                    startRowIndex: 3,
                    endRowIndex: 203,
                    startColumnIndex: 5,
                    endColumnIndex: 6,
                  },
                },
              ]
            : []),
        ],
        sheets: [
          { properties: { title: "거래" } },
          { properties: { sheetId: 1, title: "설정" } },
          { properties: { sheetId: 2, title: "종목" } },
          { properties: { sheetId: 3, title: "통화" } },
        ],
      });
    }
    if (url.includes("values:batchUpdate")) {
      const { data, valueInputOption } = JSON.parse(String(init.body));
      if (valueInputOption !== "RAW") throw new Error(valueInputOption);
      for (const { range, values } of data) {
        if (range.startsWith("'통화'")) {
          this.currencyCells.set(range.split("!")[1] ?? "", values[0][0]);
          continue;
        }
        const [, column = "", row = ""] = range.match(/!([A-Z]+)(\d+)$/) ?? [];
        // The settings start on row 4, the trades on row 5.
        const trades = range.startsWith("'거래'");
        const index = Number(row) - (trades ? 5 : 4);
        const sheet = trades ? this.rows : this.settings;
        const cells = sheet[index] ?? [];
        cells[column.charCodeAt(0) - 65] = values[0][0];
        sheet[index] = Array.from(cells, (cell) => cell ?? "");
      }
      this.afterBatch?.();
      return Response.json({});
    }
    if (method === "PUT") {
      const address = decodeURIComponent(url.split("/values/")[1] ?? "");
      // The settings start on row 4, the trades on row 5.
      const settings = address.startsWith("'종목'");
      const index = Number(address.match(/(\d+):/)?.[1]) - (settings ? 4 : 5);
      const row = JSON.parse(String(init.body)).values[0];
      (settings ? this.settings : this.rows)[index] = row;
      this.afterWrite?.(index);
      return Response.json({});
    }
    const { dataFilters, valueRenderOption } = JSON.parse(String(init.body));
    const formulas = valueRenderOption === "FORMULA";
    // Google refuses a grid range with a field it does not know (400).
    const known = new Set([
      "sheetId",
      "startRowIndex",
      "endRowIndex",
      "startColumnIndex",
      "endColumnIndex",
    ]);
    for (const { gridRange } of dataFilters) {
      if (Object.keys(gridRange).some((key) => !known.has(key))) {
        return new Response("{}", { status: 400 });
      }
    }
    const valueRanges = dataFilters.map(
      ({ gridRange: g }: { gridRange: Record<string, number> }) => {
        const trim = (row: unknown[] = []) => {
          const cells = [...row];
          while (cells.length > 0 && cells.at(-1) === "") cells.pop();
          return cells;
        };
        const values =
          g.sheetId === 2
            ? this.settings
                .map((row, r) =>
                  formulas ? (this.settingsFormulas.get(r) ?? row) : row,
                )
                .slice((g.startRowIndex ?? 0) - 3, (g.endRowIndex ?? 0) - 3)
                .map((row) =>
                  row.slice(g.startColumnIndex ?? 0, g.endColumnIndex),
                )
                .map(trim)
            : g.sheetId
              ? [[this.version]]
              : this.rows
                  .map((row, r) => {
                    if (!formulas) return row;
                    const formula = this.formulas.get(r);
                    const typed = row.map(
                      (cell, c) =>
                        this.typedAs.get(`${"ABCDEFGHIJKL"[c]}${r + 5}`) ??
                        cell,
                    );
                    if (formula === undefined) return typed;
                    return Object.assign(typed, { 3: formula });
                  })
                  .slice(
                    (g.startRowIndex ?? 0) - 4,
                    g.endRowIndex && g.endRowIndex - 4,
                  )
                  .map(trim);
        while (values.length > 0 && values.at(-1)?.length === 0) values.pop();
        return { dataFilters: [{ gridRange: g }], valueRange: { values } };
      },
    );
    this.reads += 1;
    const answer = Response.json({ valueRanges });
    this.afterRead?.(this.reads);
    return answer;
  };

  get writes() {
    return this.requests.filter(
      (r) => r.method === "PUT" || r.url.includes("values:batchUpdate"),
    );
  }

  // The spreadsheet's own updates: a format, never a value.
  get formats() {
    return this.requests.filter(
      (r) =>
        r.method === "POST" && /\/spreadsheets\/[^/]+:batchUpdate/.test(r.url),
    );
  }

  // Of those, the row insertions (#183), and the trade's day formats (#458).
  get insertions() {
    return this.formats.filter((r) => r.body.includes("insertDimension"));
  }

  get dayFormats() {
    return this.formats.filter((r) => r.body.includes("repeatCell"));
  }
}

// A clock that waits no time, keeping each wait asked in `slept`.
const clockOf = (slept: number[] = []) => ({
  sleep: async (ms: number) => {
    slept.push(ms);
  },
  random: Math.random,
});

const writer = (fake: FakeSheets, clock = clockOf()) =>
  openWriter("sheet-id", () => "token", fake.fetch, clock);

// A trade as the save screen gives it: the ID and Order cells are the module's.
const typed: Value[] = [
  46037,
  null,
  null,
  null,
  "매수",
  "005930",
  "KRW",
  2.5,
  "421e24",
  "1/2",
  null,
  "=1+1",
];

test("a new trade is one RAW update of A:L on the topmost blank row", async () => {
  const fake = new FakeSheets();
  fake.rows = [trade("tAAAAAAA1"), [], trade("tAAAAAAA3")];
  const saved = await writer(fake).save(typed);
  expect(saved).toMatchObject({ state: "saved", index: 1, retries: 0 });
  expect(fake.writes).toHaveLength(1);
  const [write] = fake.writes;
  expect(write?.url).toContain("valueInputOption=RAW");
  expect(decodeURIComponent(write?.url ?? "")).toContain("'거래'!A6:L6");
  const row = fake.rows[1] ?? [];
  expect(row[3]).toMatch(ID);
  expect(row[3]).toBe(saved.state === "saved" && saved.id);
  // Texts stored unchanged, Order empty, numbers as numbers.
  expect(row).toEqual([
    46037,
    "",
    "",
    row[3],
    "매수",
    "005930",
    "KRW",
    2.5,
    "421e24",
    "1/2",
    "",
    "=1+1",
  ]);
});

test("a lost write moves to the next blank row, and stops after three", async () => {
  const fake = new FakeSheets();
  let lose = 1;
  fake.afterWrite = (index) => {
    if (lose-- > 0) fake.rows[index] = trade("tOTHER001");
  };
  const saved = await writer(fake).save(typed);
  expect(saved).toMatchObject({ state: "saved", index: 1, retries: 1 });
  expect(fake.rows[0]?.[3]).toBe("tOTHER001");

  const always = new FakeSheets();
  always.afterWrite = (index) => {
    always.rows[index] = trade(`tOTHER00${index}`);
  };
  const lost = await writer(always).save(typed);
  expect(lost).toMatchObject({ state: "lost" });
  expect(always.writes).toHaveLength(3);

  // This ID read back, but another cell changed: another write mixed in.
  const mixed = new FakeSheets();
  mixed.afterWrite = (index) => {
    const row = mixed.rows[index] ?? [];
    if (index === 0) row[7] = 3;
  };
  expect(await writer(mixed).save(typed)).toMatchObject({ index: 1 });
});

// The block's names as the sheet answers, each by its rows' count.
const extents = async (fake: FakeSheets) => {
  const answer = await fake.fetch("https://sheets/v4/spreadsheets/s?fields=x", {
    method: "GET",
  });
  const { namedRanges } = await answer.json();
  return Object.fromEntries(
    namedRanges.map(
      (n: {
        name: string;
        range: { startRowIndex: number; endRowIndex: number };
      }) => [n.name, [n.range.startRowIndex, n.range.endRowIndex]],
    ),
  );
};

// The rows of a block, each used by a trade, but for a cell holding an error:
// a row holding only an error is not blank.
const used = (count: number) =>
  Array.from({ length: count }, (_, r) =>
    r === count - 1
      ? ["", "", "", "", "", "", "", "", "", "", "", "#REF!"]
      : trade(`t${r}`),
  );

test("with no blank row the block grows by 1,000 rows inside it, and the trade is saved on the first new row", async () => {
  const fake = new FakeSheets();
  fake.size = 3;
  fake.rows = used(3);
  const before = fake.rows.map((row) => [...row]);
  const saved = await writer(fake).save(typed);
  // Rows 0 and 1 are used, the last (index 2) moved down: the first new row is 2.
  expect(saved).toMatchObject({ state: "saved", index: 2, retries: 0 });
  // One insertion, before the block's last row, taking its format from the row
  // before (experiment 14 of #157), then the trade as usual.
  const [grow, ...others] = fake.insertions;
  expect(fake.insertions).toHaveLength(1);
  expect(JSON.parse(grow?.body ?? "")).toEqual({
    requests: [
      {
        insertDimension: {
          range: {
            sheetId: 0,
            dimension: "ROWS",
            startIndex: 4 + 3 - 1,
            endIndex: 4 + 3 - 1 + 1000,
          },
          inheritFromBefore: true,
        },
      },
    ],
  });
  expect(others).toEqual([]);
  expect(fake.writes).toHaveLength(1);
  expect(fake.size).toBe(1003);
  // No trade row moved: the rows above the insertion are as they were, and the
  // last row is 1,000 rows lower.
  expect(fake.rows.slice(0, 2)).toEqual(before.slice(0, 2));
  expect(fake.rows[2]?.[3]).toBe(saved.state === "saved" && saved.id);
  expect(fake.rows[1002]).toEqual(before[2]);
});

test("the names of the block's rows read back cover the same rows after the growth", async () => {
  const fake = new FakeSheets();
  fake.rows = Array.from({ length: 1000 }, (_, r) => trade(`t${r}`));
  const rows = (all: Record<string, number[]>) =>
    ["owl_trades", "owl_trade_checks", "owl_trade_check_levels"].map(
      (name) => all[name],
    );
  expect(rows(await extents(fake))).toEqual([
    [4, 1004],
    [4, 1004],
    [4, 1004],
  ]);
  expect(await writer(fake).save(typed)).toMatchObject({
    state: "saved",
    index: 999,
  });
  expect(rows(await extents(fake))).toEqual([
    [4, 2004],
    [4, 2004],
    [4, 2004],
  ]);
});

test("a block that did not grow stops the save: nothing written, and the name is said", async () => {
  const stuck = new FakeSheets();
  stuck.size = 2;
  stuck.rows = used(2);
  stuck.inserts = false;
  expect(await writer(stuck).save(typed)).toEqual({
    state: "notGrown",
    name: "owl_trades",
  });
  expect(stuck.writes).toHaveLength(0);
  // The trade's checks did not stretch with it: their rows would not match.
  const apart = new FakeSheets();
  apart.size = 2;
  apart.rows = used(2);
  apart.checksStretch = false;
  expect(await writer(apart).save(typed)).toEqual({
    state: "notGrown",
    name: "owl_trade_checks",
  });
  expect(apart.writes).toHaveLength(0);
});

test("a block another device grew since this save read it is not grown again", async () => {
  const fake = new FakeSheets();
  fake.size = 2;
  fake.rows = used(2);
  // After this save's read of the full block, another phone's growth lands: a
  // second insertion at the old place would push that phone's trade down.
  fake.afterRead = (n) => {
    if (n !== 1) return;
    fake.size += 1000;
    fake.rows.splice(1, 0, ...Array.from({ length: 1000 }, () => []));
  };
  expect(await writer(fake).save(typed)).toMatchObject({
    state: "saved",
    index: 1,
  });
  expect(fake.insertions).toHaveLength(0);
  expect(fake.size).toBe(1002);
});

test("a block with a blank row grows nothing", async () => {
  const fake = new FakeSheets();
  fake.rows = [trade("t1")];
  await writer(fake).save(typed);
  expect(fake.insertions).toHaveLength(0);
});

test("a new trade's day takes its cell's date format first, A of its row alone", async () => {
  // Decided 2026-12-14: a day number saved RAW showed as 46370 (#458).
  const fake = new FakeSheets();
  fake.rows = [trade("tAAAAAAA1"), [], trade("tAAAAAAA3")];
  await writer(fake).save(typed);
  expect(fake.dayFormats).toHaveLength(1);
  expect(JSON.parse(fake.dayFormats[0]?.body ?? "{}")).toEqual({
    requests: [
      {
        repeatCell: {
          range: {
            sheetId: 0,
            startRowIndex: 5,
            endRowIndex: 6,
            startColumnIndex: 0,
            endColumnIndex: 1,
          },
          cell: {
            userEnteredFormat: {
              numberFormat: { type: "DATE", pattern: "yyyy-mm-dd" },
            },
          },
          fields: "userEnteredFormat.numberFormat",
        },
      },
    ],
  });
  const order = fake.requests.map((r) =>
    fake.writes.includes(r)
      ? "values"
      : fake.dayFormats.includes(r)
        ? "format"
        : "",
  );
  expect(order.filter(Boolean)).toEqual(["format", "values"]);
});

test("a new trade with no day sends no date format", async () => {
  const fake = new FakeSheets();
  await writer(fake).save(typed.map((cell, c) => (c === 0 ? null : cell)));
  expect(fake.dayFormats).toHaveLength(0);
  expect(fake.writes).toHaveLength(1);
});

test("a day format the sheet refuses writes no trade, and no ID is claimed", async () => {
  const fake = new FakeSheets();
  const fetch = fake.fetch;
  fake.fetch = async (url, init) =>
    /\/spreadsheets\/[^/]+:batchUpdate/.test(url)
      ? new Response("{}", { status: 403 })
      : fetch(url, init);
  const said = await writer(fake).save(typed);
  expect(said).not.toHaveProperty("id");
  expect(said.state).not.toBe("saved");
  expect(fake.writes).toHaveLength(0);
});

test("a day format refused in an edit writes nothing and says nothing was sent", async () => {
  const fake = new FakeSheets();
  const shown = trade("tAAAAAAA1");
  fake.rows = [[...shown]];
  const fetch = fake.fetch;
  fake.fetch = async (url, init) =>
    /\/spreadsheets\/[^/]+:batchUpdate/.test(url)
      ? new Response("{}", { status: 403 })
      : fetch(url, init);
  const next = [...shown];
  next[0] = 46100;
  const said = await writer(fake).edit("tAAAAAAA1", shown, next);
  expect(said).not.toHaveProperty("written");
  expect(said.state).not.toBe("edited");
  expect(fake.writes).toHaveLength(0);
});

test("an edit that changes the day formats it first; one that does not sends no format", async () => {
  const fake = new FakeSheets();
  const shown = trade("tAAAAAAA1");
  fake.rows = [[...shown]];
  const next = [...shown];
  next[0] = 46100;
  await writer(fake).edit("tAAAAAAA1", shown, next);
  expect(fake.dayFormats).toHaveLength(1);
  expect(
    JSON.parse(fake.dayFormats[0]?.body ?? "{}").requests[0],
  ).toMatchObject({
    repeatCell: {
      range: {
        startRowIndex: 4,
        endRowIndex: 5,
        startColumnIndex: 0,
        endColumnIndex: 1,
      },
    },
  });
  const order = fake.requests.map((r) =>
    fake.writes.includes(r)
      ? "values"
      : fake.dayFormats.includes(r)
        ? "format"
        : "",
  );
  expect(order.filter(Boolean)).toEqual(["format", "values"]);
  expect(sentCells(fake)).toEqual({ "'거래'!A5": 46100 });

  const other = new FakeSheets();
  other.rows = [[...shown]];
  const amount = [...shown];
  amount[8] = 200;
  await writer(other).edit("tAAAAAAA1", shown, amount);
  expect(other.writes).toHaveLength(1);
  expect(other.dayFormats).toHaveLength(0);
});

test("the module's only row insertion is the block's growth in writeSave.ts", () => {
  const files = readdirSync("src", { recursive: true, withFileTypes: true });
  const code = files.filter((f) => f.isFile() && !/\.test\./.test(f.name));
  const found = code.filter((f) =>
    /insertDimension|appendDimension|InsertRange|insertRange/.test(
      readFileSync(`${f.parentPath}/${f.name}`, "utf8"),
    ),
  );
  expect(found.map((f) => f.name)).toEqual(["writeSave.ts"]);
  const source = readFileSync("src/writeSave.ts", "utf8");
  expect(source.match(/insertDimension/g)).toHaveLength(1);
  expect(source).not.toMatch(/appendDimension|insertRange/i);
});

test("a sheet of another contract version is refused, nothing written", async () => {
  const fake = new FakeSheets();
  fake.version = contract.version - 1;
  expect(await writer(fake).save(typed)).toEqual({
    state: "other",
    sheet: contract.version - 1,
    app: contract.version,
  });
  const unnamed = new FakeSheets();
  unnamed.named = false;
  expect(await writer(unnamed).save(typed)).toEqual({
    state: "other",
    app: contract.version,
  });
  // A version typed as text of digits is that version.
  const typedVersion = new FakeSheets();
  typedVersion.version = String(contract.version);
  expect(await writer(typedVersion).save(typed)).toMatchObject({
    state: "saved",
  });
  expect([...fake.writes, ...unnamed.writes]).toHaveLength(0);
});

test("a second save while one runs is refused", async () => {
  const fake = new FakeSheets();
  const save = writer(fake);
  const first = save.save(typed);
  expect(await save.save(typed)).toEqual({ state: "saving" });
  expect(await first).toMatchObject({ state: "saved", index: 0 });
  expect(fake.writes).toHaveLength(1);
  // Once it ends, the next save runs.
  expect(await save.save(typed)).toMatchObject({ state: "saved", index: 1 });
});

// #453: a save that meets an ID write waits for it and then runs as any save.
test("a save pressed while fillIds or splitIds writes waits, then is written once", async () => {
  const hand = new FakeSheets();
  hand.rows = [trade("tAAAAAAA1").map((cell, c) => (c === 3 ? "" : cell))];
  const w = writer(hand);
  const ids = w.fillIds();
  const saved = w.save(typed);
  expect(await ids).toMatchObject({ state: "ided" });
  expect(await saved).toMatchObject({ state: "saved", index: 1 });
  expect(hand.rows).toHaveLength(2);
  expect(hand.writes).toHaveLength(2);

  const copied = new FakeSheets();
  copied.rows = [trade("tAAAAAAA1"), trade("tAAAAAAA1")];
  const s = writer(copied);
  const shown = copied.rows.map((row) => shownOf(row as Value[]));
  const splitting = s.splitIds(shown);
  const second = s.save(typed);
  expect(await splitting).toMatchObject({ state: "split" });
  expect(await second).toMatchObject({ state: "saved", index: 2 });
  expect(copied.rows).toHaveLength(3);
});

test("two saves meeting an ID write: one is written, the other is refused as ever", async () => {
  const fake = new FakeSheets();
  fake.rows = [trade("tAAAAAAA1").map((cell, c) => (c === 3 ? "" : cell))];
  const w = writer(fake);
  const ids = w.fillIds();
  const first = w.save(typed);
  const again = w.save(typed);
  await ids;
  const answers = [await first, await again].map((a) => a.state).sort();
  expect(answers).toEqual(["saved", "saving"]);
  expect(fake.rows).toHaveLength(2);
});

test("an ID write that ends in trouble does not hold the waiting save back", async () => {
  const fake = new FakeSheets();
  fake.rows = [trade("tAAAAAAA1").map((cell, c) => (c === 3 ? "" : cell))];
  const fetch = fake.fetch;
  fake.fetch = async (url, init) =>
    url.includes("values:batchUpdate")
      ? new Response("{}", { status: 400 })
      : fetch(url, init);
  const w = writer(fake);
  const ids = w.fillIds();
  const saved = w.save(typed);
  expect(await ids).toMatchObject({ state: "failed" });
  expect(await saved).toMatchObject({ state: "saved" });
  // The lock is free afterwards.
  expect(await w.save(typed)).toMatchObject({ state: "saved" });
});

test("a write's 429 is waited out by request.ts' rule", async () => {
  // The update itself answers "too many requests" `times` times.
  const tooMany = (times: number) => {
    const fake = new FakeSheets();
    const fetch = fake.fetch;
    fake.fetch = async (url, init) =>
      init.method === "PUT" && times-- > 0
        ? new Response("{}", { status: 429 })
        : fetch(url, init);
    return fake;
  };
  const slept: number[] = [];
  const fake = tooMany(2);
  expect(await writer(fake, clockOf(slept)).save(typed)).toMatchObject({
    state: "saved",
  });
  expect(slept).toHaveLength(2);
  // Five in a row: request.ts gives up, and the update may yet have landed.
  const busy = tooMany(5);
  const gaveUp = await writer(busy).save(typed);
  expect(gaveUp).toEqual({ state: "busy", id: expect.stringMatching(ID) });
  // Each of the five was refused before the fake stored it.
  expect(busy.writes).toHaveLength(0);
});

test("trouble after the update was sent carries the ID to look for", async () => {
  const fake = new FakeSheets();
  // The update lands, then the read-back fails.
  fake.afterWrite = () => {
    fake.statuses = [500];
  };
  const saved = await writer(fake).save(typed);
  expect(saved).toEqual({ state: "failed", id: fake.rows[0]?.[3] });
  expect(fake.rows[0]?.[3]).toMatch(ID);
  // Trouble before any update carries none.
  const save = writer(fake);
  fake.statuses = [500];
  expect(await save.save(typed)).toEqual({ state: "failed" });
  // A save that ended in trouble lets the next one run.
  delete fake.afterWrite;
  expect(await save.save(typed)).toMatchObject({ state: "saved" });
});

test("a retry after a lost answer finds the ID and writes nothing", async () => {
  const fake = new FakeSheets();
  fake.rows = [trade("tAAAAAAA1"), [], trade("tKEPT0001")];
  // The ID as the earlier save answered it, case aside.
  expect(await writer(fake).save(typed, "tkept0001")).toEqual({
    state: "found",
    id: "tKEPT0001",
    index: 2,
  });
  // Below the block too: the read goes to the sheet's end.
  fake.size = 2;
  expect(await writer(fake).save(typed, "tKEPT0001")).toMatchObject({
    state: "found",
    index: 2,
  });
  expect(fake.writes).toHaveLength(0);
});

test("a retry whose write never landed writes again with the same ID", async () => {
  const fake = new FakeSheets();
  fake.rows = [trade("tAAAAAAA1")];
  expect(await writer(fake).save(typed, "tKEPT0001")).toMatchObject({
    state: "saved",
    id: "tKEPT0001",
    index: 1,
  });
  expect(fake.rows[1]?.[3]).toBe("tKEPT0001");
  // Trouble before this retry's update still carries the ID: the earlier
  // update may land yet.
  fake.statuses = [500];
  expect(await writer(fake).save(typed, "tKEPT0002")).toEqual({
    state: "failed",
    id: "tKEPT0002",
  });
});

test("the checks after a save report a removed ID and write nothing", async () => {
  const fake = new FakeSheets();
  fake.rows = [trade("tAAAAAAA1")];
  const save = writer(fake);
  const saved = await save.save(typed);
  if (saved.state !== "saved") throw new Error(saved.state);
  // Someone clears the saved row (or another write takes it).
  fake.rows[saved.index] = [];
  // The delayed check, a few seconds after the save.
  expect(await save.check([saved.id, "taaaaaaa1"])).toEqual({
    state: "checked",
    missing: [saved.id],
  });
  expect(fake.writes).toHaveLength(1);
  // The next refresh, on the rows the read module gives (no value as null).
  const read = [trade("tAAAAAAA1"), [null, null, null, null]];
  expect(missingIds([saved.id, "tAAAAAAA1"], read)).toEqual([saved.id]);
});

test("a check of a sheet of another version is refused", async () => {
  const fake = new FakeSheets();
  fake.version = contract.version + 1;
  expect(await writer(fake).check(["tKEPT0001"])).toEqual({
    state: "other",
    sheet: contract.version + 1,
    app: contract.version,
  });
  fake.statuses = [500];
  expect(await writer(fake).check([])).toEqual({ state: "failed" });
});

test("no request of a save sends null", async () => {
  const fake = new FakeSheets();
  fake.afterWrite = (index) => {
    if (index === 0) fake.rows[0] = trade("tOTHER001");
  };
  expect(await writer(fake).save(typed)).toMatchObject({ retries: 1 });
  expect(fake.writes).toHaveLength(2);
  for (const { body } of fake.requests) expect(body).not.toContain("null");
});

// A trade row as the app showed it, through the read module: no value as null.
const shownOf = (row: Value[]) => row.map(value);

test("a trade is found by its ID in a fresh read, after a sort", async () => {
  const fake = new FakeSheets();
  fake.rows = [trade("tAAAAAAA1"), trade("tAAAAAAA2")];
  const save = writer(fake);
  // Someone sorts the sheet after the app read it.
  fake.rows.reverse();
  expect(await save.find("taaaaaaa1")).toEqual({
    state: "found",
    rows: [{ index: 1, cells: shownOf(trade("tAAAAAAA1")) }],
  });
  // A copied row shares the ID: both are given.
  fake.rows.push(trade("tAAAAAAA1"));
  expect(await save.find("tAAAAAAA1")).toMatchObject({
    rows: [{ index: 1 }, { index: 2 }],
  });
  expect(await save.find("tGONE0001")).toEqual({ state: "found", rows: [] });
  expect(fake.writes).toHaveLength(0);
});

test("an edit changes the row now holding the ID, D and B as read", async () => {
  const fake = new FakeSheets();
  const shown = trade("tAAAAAAA1");
  // An Order a person typed in hidden B: the app shows it, never changes it.
  shown[1] = 3;
  fake.rows = [trade("tAAAAAAA2"), [...shown]];
  const save = writer(fake);
  fake.rows.reverse();
  const next = [...typed];
  next[1] = 7;
  next[3] = "tNOTTHIS1";
  const edited = await save.edit("tAAAAAAA1", shown, next);
  expect(edited).toEqual({
    state: "edited",
    index: 0,
    row: shownOf([46037, 3, null, "tAAAAAAA1", ...typed.slice(4)]),
    differs: [],
  });
  // One request, of that row's changed cells only: neither the ID nor the
  // Order is sent, and the row with another ID is untouched.
  expect(fake.writes).toHaveLength(1);
  expect(sentCells(fake)).toEqual({
    "'거래'!A5": 46037,
    "'거래'!F5": "005930",
    "'거래'!G5": "KRW",
    "'거래'!H5": 2.5,
    "'거래'!I5": "421e24",
    "'거래'!J5": "1/2",
    "'거래'!L5": "=1+1",
  });
  expect(fake.rows[1]).toEqual(trade("tAAAAAAA2"));
});

// The cells a batched write sent, by their addresses.
const sentCells = (fake: FakeSheets, n = 0) =>
  Object.fromEntries(
    JSON.parse(fake.writes[n]?.body ?? "{}").data.map(
      (one: { range: string; values: unknown[][] }) => [
        one.range,
        one.values[0]?.[0],
      ],
    ),
  );

// What the app showed of a trade, with some cells changed by their columns.
const withCells = (shown: readonly Value[], cells: Record<number, Value>) =>
  Object.assign([...shown], cells);

test("an edit sends the changed cell alone; an emptied one as an empty text", async () => {
  const fake = new FakeSheets();
  fake.rows = [trade("tAAAAAAA1")];
  const save = writer(fake);
  const shown = shownOf(trade("tAAAAAAA1"));
  const amount = withCells(shown, { 8: 250 });
  expect(await save.edit("tAAAAAAA1", shown, amount)).toMatchObject({
    state: "edited",
    row: amount,
    differs: [],
  });
  expect(sentCells(fake)).toEqual({ "'거래'!I5": 250 });
  const emptied = withCells(amount, { 7: null });
  await save.edit("tAAAAAAA1", amount, emptied);
  expect(sentCells(fake, 1)).toEqual({ "'거래'!H5": "" });
  // Nothing changed, nothing written.
  expect(await save.edit("tAAAAAAA1", emptied, emptied)).toMatchObject({
    state: "edited",
    differs: [],
  });
  expect(fake.writes).toHaveLength(2);
});

test("an edit leaves a formula in a cell it does not change, and never writes over one", async () => {
  const fake = new FakeSheets();
  fake.rows = [withCells(trade("tAAAAAAA1"), { 9: "#REF!", 11: "filled" })];
  // The amount is worked out from the quantity, the fee shows an error, and
  // the note is filled by a formula elsewhere: its own cell holds nothing.
  fake.typedAs.set("I5", "=H5*100").set("J5", "=#REF!+1").set("L5", "");
  const shown = shownOf(fake.rows[0] as Value[]);
  const save = writer(fake);
  for (const c of [8, 9, 11]) {
    const next = withCells(shown, { 7: 5, [c]: 9 });
    expect(await save.edit("tAAAAAAA1", shown, next)).toEqual({
      state: "formula",
      columns: [c],
    });
  }
  expect(fake.writes).toHaveLength(0);
  // The quantity changes, and the amount follows it: that is no difference.
  fake.afterBatch = () => {
    (fake.rows[0] ?? [])[8] = 500;
  };
  const next = withCells(shown, { 7: 5 });
  expect(await save.edit("tAAAAAAA1", shown, next)).toMatchObject({
    state: "edited",
    differs: [],
  });
  expect(sentCells(fake)).toEqual({ "'거래'!H5": 5 });
});

test("an ID cell holding a formula refuses every edit", async () => {
  const fake = new FakeSheets();
  fake.rows = [trade("tAAAAAAA1")];
  fake.formulas.set(0, '="tAAAAAAA1"');
  expect(
    await writer(fake).edit("tAAAAAAA1", trade("tAAAAAAA1"), typed),
  ).toEqual({ state: "formula", columns: [3] });
  expect(fake.writes).toHaveLength(0);
});

test("a text that begins with = is no formula", async () => {
  const fake = new FakeSheets();
  fake.rows = [withCells(trade("tAAAAAAA1"), { 11: "=1+1" })];
  const shown = shownOf(fake.rows[0] as Value[]);
  const next = withCells(shown, { 11: "a note" });
  expect(await writer(fake).edit("tAAAAAAA1", shown, next)).toMatchObject({
    state: "edited",
  });
});

test("a sort between an edit's reads keeps each row's formulas its own", async () => {
  const fake = new FakeSheets();
  fake.rows = [trade("tAAAAAAA1"), trade("tAAAAAAA2")];
  fake.typedAs.set("I5", "=1*100");
  fake.afterRead = (n) => {
    if (n === 1) fake.rows.reverse();
  };
  const shown = shownOf(trade("tAAAAAAA1"));
  const next = withCells(shown, { 8: 250 });
  expect(await writer(fake).edit("tAAAAAAA1", shown, next)).toEqual({
    state: "formula",
    columns: [8],
  });
});

test("with a shared ID, the formulas looked at are the row's that is written", async () => {
  const shown = shownOf(withCells(trade("tAAAAAAA1"), { 8: 300 }));
  const next = withCells(shown, { 8: 250 });
  // The copy that matches has a formula for its ID and its amount; the row
  // above holds the ID typed.
  const copied = new FakeSheets();
  copied.rows = [trade("tAAAAAAA1"), [...shown]];
  copied.formulas.set(1, "=D5");
  copied.typedAs.set("I6", "=H6*300");
  expect(await writer(copied).edit("tAAAAAAA1", shown, next)).toEqual({
    state: "formula",
    columns: [3],
  });
  // Both typed, and a sort between the two reads swaps them.
  const sorted = new FakeSheets();
  sorted.rows = [trade("tAAAAAAA1"), [...shown]];
  sorted.typedAs.set("I6", "=H6*300");
  sorted.afterRead = (n) => {
    if (n === 1) sorted.rows.reverse();
  };
  expect(await writer(sorted).edit("tAAAAAAA1", shown, next)).toMatchObject({
    state: "changed",
  });
  expect([...copied.writes, ...sorted.writes]).toHaveLength(0);
});

test("a trade sorted around an edit's write is followed, or the row written is told", async () => {
  const shown = shownOf(trade("tAAAAAAA1"));
  const next = withCells(shown, { 8: 250 });
  // After the write: the trade holds it, on its new row.
  const after = new FakeSheets();
  after.rows = [trade("tAAAAAAA1"), trade("tAAAAAAA2")];
  after.afterBatch = () => {
    after.rows.reverse();
  };
  expect(await writer(after).edit("tAAAAAAA1", shown, next)).toMatchObject({
    state: "edited",
    index: 1,
    differs: [],
  });
  // Just before it: another trade's row took the amount.
  const before = new FakeSheets();
  before.rows = [trade("tAAAAAAA1"), trade("tAAAAAAA2")];
  before.afterRead = (n) => {
    if (n === 2) before.rows.reverse();
  };
  expect(await writer(before).edit("tAAAAAAA1", shown, next)).toEqual({
    state: "moved",
    row: 5,
    written: true,
  });
});

test("an edit writes nothing when one cell differs from what was shown", async () => {
  const fake = new FakeSheets();
  const shown = trade("tAAAAAAA1");
  fake.rows = [[...shown]];
  // Someone changes the quantity in the sheet after the app read it.
  (fake.rows[0] ?? [])[7] = 2;
  expect(await writer(fake).edit("tAAAAAAA1", shown, typed)).toEqual({
    state: "changed",
    rows: [{ index: 0, cells: shownOf(fake.rows[0] as Value[]) }],
  });
  expect(fake.writes).toHaveLength(0);
});

test("an edit compares values, not what the sheet displays", async () => {
  const fake = new FakeSheets();
  // The sheet displays `2026. 1. 15`; read unformatted, it is 46037.
  fake.rows = [[46037, "", "", "tAAAAAAA1", "매수", "AAPL", "USD", 1, 100]];
  const shown = shownOf([...(fake.rows[0] as Value[]), "", "", ""]);
  expect(await writer(fake).edit("tAAAAAAA1", shown, typed)).toMatchObject({
    state: "edited",
  });
  // The last read before the write, after the names and the formulas.
  expect(fake.requests[2]?.body).toContain("UNFORMATTED_VALUE");
});

test("an edit takes a shown row as the read module gives it, short", async () => {
  const fake = new FakeSheets();
  fake.rows = [trade("tAAAAAAA1")];
  // The read module leaves out the empty cells at a row's end.
  const shown = shownOf(trade("tAAAAAAA1")).slice(0, 9);
  expect(await writer(fake).edit("tAAAAAAA1", shown, typed)).toMatchObject({
    state: "edited",
  });
});

test("trouble after an edit's update says it may have landed", async () => {
  const fake = new FakeSheets();
  fake.rows = [trade("tAAAAAAA1")];
  // The update lands, then the read-back fails.
  fake.afterBatch = () => {
    fake.statuses = [500];
  };
  const save = writer(fake);
  expect(await save.edit("tAAAAAAA1", trade("tAAAAAAA1"), typed)).toEqual({
    state: "failed",
    written: true,
  });
  // Trouble before any update says nothing of the kind.
  delete fake.afterBatch;
  fake.statuses = [500];
  expect(await save.edit("tAAAAAAA1", trade("tAAAAAAA1"), typed)).toEqual({
    state: "failed",
  });
});

test("an edit never writes a row below the write name", async () => {
  const fake = new FakeSheets();
  fake.size = 2;
  // A row copied below the block holds the ID.
  fake.rows = [trade("tAAAAAAA2"), [], trade("tAAAAAAA1")];
  const save = writer(fake);
  expect(await save.edit("tAAAAAAA1", trade("tAAAAAAA1"), typed)).toEqual({
    state: "outside",
    indexes: [2],
  });
  expect(fake.writes).toHaveLength(0);
  // With the same ID inside the block too, only that row is changed.
  fake.rows[1] = trade("tAAAAAAA1");
  expect(await save.edit("tAAAAAAA1", trade("tAAAAAAA1"), typed)).toMatchObject(
    { state: "edited", index: 1 },
  );
  expect(fake.rows[2]).toEqual(trade("tAAAAAAA1"));
});

test("an edit of an ID no row holds writes nothing: the trade is gone", async () => {
  const fake = new FakeSheets();
  fake.rows = [trade("tAAAAAAA2")];
  expect(
    await writer(fake).edit("tAAAAAAA1", trade("tAAAAAAA1"), typed),
  ).toEqual({ state: "gone" });
  expect(fake.writes).toHaveLength(0);
});

test("an edit of an ID two matching rows share writes nothing", async () => {
  const fake = new FakeSheets();
  fake.rows = [trade("tAAAAAAA1"), trade("tAAAAAAA2"), trade("tAAAAAAA1")];
  expect(
    await writer(fake).edit("tAAAAAAA1", trade("tAAAAAAA1"), typed),
  ).toEqual({ state: "shared", indexes: [0, 2] });
  // Only one matches what was shown: that one is changed.
  (fake.rows[0] ?? [])[7] = 2;
  expect(
    await writer(fake).edit("tAAAAAAA1", trade("tAAAAAAA1"), typed),
  ).toMatchObject({ state: "edited", index: 2 });
  expect(fake.writes).toHaveLength(1);
});

test("an edit read back otherwise tells the row to check", async () => {
  const fake = new FakeSheets();
  fake.rows = [trade("tAAAAAAA1")];
  // Another writer changes the quantity between the update and the read-back.
  fake.afterBatch = () => {
    (fake.rows[0] ?? [])[7] = 9;
  };
  expect(
    await writer(fake).edit("tAAAAAAA1", trade("tAAAAAAA1"), typed),
  ).toEqual({ state: "moved", row: 5, written: true });
});

test("an edit of a sheet of another version is refused, nothing written", async () => {
  const fake = new FakeSheets();
  fake.rows = [trade("tAAAAAAA1")];
  fake.version = contract.version + 1;
  const save = writer(fake);
  expect(await save.edit("tAAAAAAA1", trade("tAAAAAAA1"), typed)).toEqual({
    state: "other",
    sheet: contract.version + 1,
    app: contract.version,
  });
  expect(await save.find("tAAAAAAA1")).toMatchObject({ state: "other" });
  expect(fake.writes).toHaveLength(0);
});

test("an edit waits for no save: one write at a time", async () => {
  const fake = new FakeSheets();
  fake.rows = [trade("tAAAAAAA1")];
  const save = writer(fake);
  const first = save.save(typed);
  expect(await save.edit("tAAAAAAA1", trade("tAAAAAAA1"), typed)).toEqual({
    state: "saving",
  });
  await first;
  expect(fake.writes).toHaveLength(1);
});

test("an emptying sends A:L as empty texts and the row reads back blank", async () => {
  const fake = new FakeSheets();
  fake.rows = [trade("tAAAAAAA2"), trade("tAAAAAAA1")];
  const save = writer(fake);
  fake.rows.reverse();
  expect(await save.empty("tAAAAAAA1", trade("tAAAAAAA1"))).toEqual({
    state: "edited",
    index: 0,
    row: Array(12).fill(null),
    differs: [],
  });
  expect(fake.writes).toHaveLength(1);
  const body = JSON.parse(fake.writes[0]?.body ?? "{}");
  expect(body.range).toBe("'거래'!A5:L5");
  // The ID and the Order go too: the row is left for the next trade.
  expect(body.values).toEqual([Array(12).fill("")]);
  expect(fake.rows[1]).toEqual(trade("tAAAAAAA2"));
});

test("an emptying writes nothing when a cell differs from what was shown", async () => {
  const fake = new FakeSheets();
  fake.rows = [trade("tAAAAAAA1")];
  (fake.rows[0] ?? [])[11] = "a memo typed since";
  const save = writer(fake);
  expect(await save.empty("tAAAAAAA1", trade("tAAAAAAA1"))).toMatchObject({
    state: "changed",
  });
  expect(await save.empty("tGONE0001", trade("tGONE0001"))).toEqual({
    state: "gone",
  });
  expect(fake.writes).toHaveLength(0);
});

test("an emptying never clears a formula: the cells are named, nothing written", async () => {
  const fake = new FakeSheets();
  fake.rows = [withCells(trade("tAAAAAAA1"), { 9: "#REF!", 11: "filled" })];
  // The amount is worked out, the fee shows an error, and the note is filled
  // by a formula elsewhere.
  fake.typedAs.set("I5", "=3*100").set("J5", "=#REF!+1").set("L5", "");
  const shown = shownOf(fake.rows[0] as Value[]);
  const save = writer(fake);
  expect(await save.empty("tAAAAAAA1", shown)).toEqual({
    state: "formula",
    columns: [8, 9, 11],
  });
  fake.formulas.set(0, '="tAAAAAAA1"');
  expect(await save.empty("tAAAAAAA1", shown)).toEqual({
    state: "formula",
    columns: [3],
  });
  expect(fake.writes).toHaveLength(0);
});

test("a trade sorted away just before its emptying: the row cleared instead is told", async () => {
  const fake = new FakeSheets();
  fake.rows = [trade("tAAAAAAA1"), trade("tAAAAAAA2")];
  // After the last read before the write.
  fake.afterRead = (n) => {
    if (n === 2) fake.rows.reverse();
  };
  expect(await writer(fake).empty("tAAAAAAA1", trade("tAAAAAAA1"))).toEqual({
    state: "moved",
    row: 5,
    written: true,
  });
  expect(fake.rows[1]).toEqual(trade("tAAAAAAA1"));
});

test("a shared ID refuses an emptying, though one row alone matches", async () => {
  // A sort before the write could swap the two, and the ID would not tell.
  const fake = new FakeSheets();
  fake.rows = [
    trade("tAAAAAAA1"),
    withCells(trade("tAAAAAAA1"), { 8: 300 }) as unknown[],
  ];
  expect(await writer(fake).empty("tAAAAAAA1", trade("tAAAAAAA1"))).toEqual({
    state: "shared",
    indexes: [0, 1],
  });
  expect(fake.writes).toHaveLength(0);
});

test("a trade on the row right after its emptying is no difference; a cell typed there is", async () => {
  const fake = new FakeSheets();
  fake.rows = [trade("tAAAAAAA1"), trade("tAAAAAAA2")];
  const save = writer(fake);
  // A sort, or another phone's new trade, puts a trade there.
  fake.afterWrite = () => {
    fake.rows.reverse();
  };
  expect(await save.empty("tAAAAAAA1", trade("tAAAAAAA1"))).toEqual({
    state: "edited",
    index: 0,
    row: Array(12).fill(null),
    differs: [],
  });
  fake.afterWrite = (index) => {
    (fake.rows[index] ?? [])[11] = "typed since";
  };
  expect(await save.empty("tAAAAAAA2", trade("tAAAAAAA2"))).toMatchObject({
    state: "edited",
    differs: ["L"],
  });
});

const settingsRow = (code: string): unknown[] => [code, "", "주식", 0.1];

test("cells that must still be blank go in one request over three rows", async () => {
  const fake = new FakeSheets();
  fake.settings = [
    settingsRow("AAPL"),
    settingsRow("MSFT"),
    settingsRow("NVDA"),
  ];
  // Someone types MSFT's name after the app read the sheet.
  (fake.settings[1] ?? [])[1] = "Microsoft";
  const filled = await writer(fake).fill("owl_ticker_settings", [
    { row: 0, column: 1, value: "Apple" },
    { row: 1, column: 1, value: "MS" },
    { row: 2, column: 1, value: "Nvidia" },
  ]);
  expect(filled).toEqual({ state: "filled", taken: ["B5"], differs: [] });
  expect(fake.writes).toHaveLength(1);
  const body = JSON.parse(fake.writes[0]?.body ?? "{}");
  expect(body.data.map((d: { range: string }) => d.range)).toEqual([
    "'종목'!B4",
    "'종목'!B6",
  ]);
  expect(fake.settings.map((row) => row[1])).toEqual([
    "Apple",
    "Microsoft",
    "Nvidia",
  ]);
});

test("a cell another write changes after the fill lands is named", async () => {
  const fake = new FakeSheets();
  fake.settings = [settingsRow("AAPL")];
  // The write lands, then another one over it.
  fake.afterBatch = () => {
    (fake.settings[0] ?? [])[4] = 999;
  };
  const save = writer(fake);
  expect(
    await save.fill("owl_ticker_settings", [
      { row: 0, column: 4, value: 123.5 },
    ]),
  ).toEqual({ state: "filled", taken: [], differs: ["E4"] });
});

test("nothing is filled outside the name or on a name not the app's", async () => {
  const fake = new FakeSheets();
  const save = writer(fake);
  // F is the settings' check column, past the name's A:E.
  expect(
    await save.fill("owl_ticker_settings", [{ row: 0, column: 5, value: 1 }]),
  ).toEqual({ state: "failed" });
  expect(
    await save.fill("owl_ticker_settings", [{ row: 200, column: 0, value: 1 }]),
  ).toEqual({ state: "failed" });
  // The contract marks the version as read by the app.
  expect(
    await save.fill("owl_contract_version", [{ row: 0, column: 0, value: 1 }]),
  ).toEqual({ state: "failed" });
  expect(fake.writes).toHaveLength(0);
});

test("a fill sends no null, and a sheet of another version gets none", async () => {
  const fake = new FakeSheets();
  const save = writer(fake);
  expect(
    await save.fill("owl_ticker_settings", [
      { row: 0, column: 0, value: null },
    ]),
  ).toMatchObject({ state: "filled" });
  for (const { body } of fake.requests) expect(body).not.toContain("null");
  const other = new FakeSheets();
  other.version = contract.version + 1;
  expect(
    await writer(other).fill("owl_ticker_settings", [
      { row: 0, column: 0, value: "AAPL" },
    ]),
  ).toEqual({
    state: "other",
    sheet: contract.version + 1,
    app: contract.version,
  });
  expect(await writer(other).empty("t1", trade("t1"))).toMatchObject({
    state: "other",
  });
  expect(other.writes).toHaveLength(0);
});

test("a fill or an emptying waits for no save: one write at a time", async () => {
  const fake = new FakeSheets();
  const save = writer(fake);
  const first = save.save(typed);
  expect(await save.empty("t1", trade("t1"))).toEqual({ state: "saving" });
  expect(await save.fill("owl_ticker_settings", [])).toEqual({
    state: "saving",
  });
  await first;
});

test("a settings row is changed only if it still shows what was read", async () => {
  const fake = new FakeSheets();
  fake.settings = [settingsRow("AAPL"), settingsRow("MSFT")];
  // As the read module gives it: no value as null, empty cells at the end
  // left out.
  const shown = [..."MSFT,,주식".split(",").map((c) => c || null), 0.1];
  const next: Value[] = ["MSFT", "Microsoft", "주식", 0.2, null];
  expect(
    await writer(fake).update("owl_ticker_settings", 1, shown, next),
  ).toEqual({
    state: "edited",
    index: 1,
    row: ["MSFT", "Microsoft", "주식", 0.2, null],
    differs: [],
  });
  // One update of that row's A:E only: F on is the sheet's check columns.
  expect(fake.writes).toHaveLength(1);
  const body = JSON.parse(fake.writes[0]?.body ?? "{}");
  expect(body.range).toBe("'종목'!A5:E5");
  expect(body.values).toEqual([["MSFT", "Microsoft", "주식", 0.2, ""]]);
  expect(fake.writes[0]?.url).toContain("valueInputOption=RAW");
  expect(fake.settings[0]).toEqual(settingsRow("AAPL"));
});

test("a settings row changed since the read is not written", async () => {
  const fake = new FakeSheets();
  fake.settings = [settingsRow("AAPL")];
  // Someone types a target weight after the app read the sheet.
  (fake.settings[0] ?? [])[3] = 0.3;
  const shown = ["AAPL", null, "주식", 0.1, null];
  expect(
    await writer(fake).update("owl_ticker_settings", 0, shown, shown),
  ).toEqual({
    state: "changed",
    rows: [{ index: 0, cells: ["AAPL", null, "주식", 0.3, null] }],
  });
  expect(fake.writes).toHaveLength(0);
});

test("a row holding an error is never written over, a trade's included", async () => {
  // A formula showing `#N/A` reads as no value, as an empty cell does: only
  // the fresh read tells them apart.
  const fake = new FakeSheets();
  fake.settings = [["AAPL", "", "주식", 0.1, "#N/A"]];
  const row: Value[] = ["AAPL", null, "주식", 0.1, null];
  expect(await writer(fake).update("owl_ticker_settings", 0, row, row)).toEqual(
    { state: "changed", rows: [{ index: 0, cells: row }] },
  );
  fake.rows = [[...trade("tAAAAAAA1").slice(0, 11), "#REF!"]];
  const save = writer(fake);
  // An error shows as nothing: what would write that cell names it.
  const refused = { state: "formula", columns: [11] };
  const shown = trade("tAAAAAAA1");
  expect(await save.edit("tAAAAAAA1", shown, typed)).toEqual(refused);
  expect(await save.empty("tAAAAAAA1", shown)).toEqual(refused);
  expect(fake.writes).toHaveLength(0);
});

test("a settings row read back otherwise names the cells", async () => {
  const fake = new FakeSheets();
  fake.settings = [settingsRow("AAPL")];
  fake.afterWrite = (index) => {
    (fake.settings[index] ?? [])[4] = 999;
  };
  const shown = ["AAPL", null, "주식", 0.1, null];
  expect(
    await writer(fake).update("owl_ticker_settings", 0, shown, [
      "AAPL",
      null,
      "주식",
      0.1,
      150,
    ]),
  ).toMatchObject({ state: "edited", differs: ["E4"] });
});

test("a row is updated only on a write name, inside it, never the trades", async () => {
  const fake = new FakeSheets();
  fake.rows = [trade("tAAAAAAA1")];
  const save = writer(fake);
  const row: Value[] = ["AAPL", null, "주식", 0.1, null];
  // The trades are found by ID: a row number holds for one read only.
  expect(await save.update("owl_trades", 0, trade("tAAAAAAA1"), typed)).toEqual(
    { state: "failed" },
  );
  expect(await save.update("owl_contract_version", 0, [8], [9])).toEqual({
    state: "failed",
  });
  // Past the name's 200 rows, or past its five columns.
  expect(await save.update("owl_ticker_settings", 200, row, row)).toEqual({
    state: "failed",
  });
  expect(await save.update("owl_ticker_settings", 0, row, [...row, 1])).toEqual(
    { state: "failed" },
  );
  expect(fake.writes).toHaveLength(0);
});

test("an update of a sheet of another version is refused, and waits for no save", async () => {
  const fake = new FakeSheets();
  fake.version = contract.version - 1;
  const row: Value[] = ["AAPL", null, "주식", 0.1, null];
  expect(await writer(fake).update("owl_ticker_settings", 0, row, row)).toEqual(
    { state: "other", sheet: contract.version - 1, app: contract.version },
  );
  expect(fake.writes).toHaveLength(0);
  const busy = new FakeSheets();
  const save = writer(busy);
  const first = save.save(typed);
  expect(await save.update("owl_ticker_settings", 0, row, row)).toEqual({
    state: "saving",
  });
  await first;
});

// The ranges and values of the one batched write sent.
const batched = (fake: FakeSheets) => {
  expect(fake.writes).toHaveLength(1);
  const { data } = JSON.parse(fake.writes[0]?.body ?? "{}");
  return data.map((d: { range: string; values: unknown[][] }) => [
    d.range,
    d.values[0]?.[0],
  ]);
};

const TODAY = 46367; // 2026-12-11

test("a typed price goes to its code's row, the day beside it, nothing else", async () => {
  const fake = new FakeSheets();
  fake.settings = [settingsRow("AAPL"), [" samsung ", "삼성", "주식", 0.2]];
  // As the last read showed it, the code typed otherwise than on Home.
  const shown = { row: [" samsung ", "삼성", "주식", 0.2] };
  expect(await writer(fake).price("SAMSUNG", shown, 71000, TODAY)).toEqual({
    state: "priced",
    index: 1,
    differs: [],
  });
  expect(batched(fake)).toEqual([
    ["'종목'!E5", 71000],
    ["'종목'!F5", TODAY],
  ]);
  expect(fake.settings[1]).toEqual([
    " samsung ",
    "삼성",
    "주식",
    0.2,
    71000,
    TODAY,
  ]);
  expect(fake.settings[0]).toEqual(settingsRow("AAPL"));
});

test("a code with no row takes the topmost row blank to its date, as text", async () => {
  const fake = new FakeSheets();
  fake.settings = [
    settingsRow("AAPL"),
    // A target weight left on a row with no code, then a date alone.
    ["", "", "", 0.3],
    ["", "", "", "", "", 46000],
  ];
  expect(await writer(fake).price("005930", {}, 71000.5, TODAY)).toEqual({
    state: "priced",
    index: 3,
    differs: [],
  });
  expect(batched(fake)).toEqual([
    ["'종목'!A7", "005930"],
    ["'종목'!E7", 71000.5],
    ["'종목'!F7", TODAY],
  ]);
});

test("a code typed as a number is its row; a formula showing nothing is no blank row", async () => {
  const fake = new FakeSheets();
  fake.settings = [[7203, "", "주식"], ["", "", "", ""], []];
  // Row 2 shows nothing, but its name cell is the person's formula.
  fake.settingsFormulas.set(1, ["", '=IF(A5="","",A5)']);
  const save = writer(fake);
  expect(
    await save.price("7203", { row: [7203, null, "주식"] }, 2500, TODAY),
  ).toMatchObject({ state: "priced", index: 0 });
  fake.requests = [];
  expect(await save.price("NEW", {}, 10, TODAY)).toMatchObject({
    state: "priced",
    index: 2,
  });
  expect(batched(fake)[0]).toEqual(["'종목'!A6", "NEW"]);
});

test("a price or date cell holding a formula is never written over", async () => {
  const fake = new FakeSheets();
  fake.settings = [
    ["AAPL", "", "주식", 0.1, 180, TODAY - 1],
    ["MSFT", "", "주식", 0.1, 400, TODAY - 1],
  ];
  // Each formula shows what the app read, so the values alone match.
  fake.settingsFormulas.set(0, ["AAPL", "", "주식", 0.1, "=90*2", TODAY - 1]);
  fake.settingsFormulas.set(1, ["MSFT", "", "주식", 0.1, 400, "=TODAY()-1"]);
  const save = writer(fake);
  const row = (code: string, price: number) => ({
    row: [code, null, "주식", 0.1, price],
    day: TODAY - 1,
  });
  expect(await save.price("AAPL", row("AAPL", 180), 200, TODAY)).toEqual({
    state: "formula",
    cells: ["E4"],
  });
  expect(await save.price("MSFT", row("MSFT", 400), null, TODAY)).toEqual({
    state: "formula",
    cells: ["F5"],
  });
  expect(fake.writes).toHaveLength(0);
});

test("a code on two settings rows has its price written on the first only", async () => {
  const fake = new FakeSheets();
  fake.settings = [settingsRow("AAPL"), settingsRow("aapl ")];
  const shown = { row: ["AAPL", null, "주식", 0.1] };
  expect(await writer(fake).price("AAPL", shown, 150, TODAY)).toMatchObject({
    state: "priced",
    index: 0,
  });
  expect(fake.settings[1]).toEqual(settingsRow("aapl "));
});

test("a code's row changed since the read is not written, its price said", async () => {
  const fake = new FakeSheets();
  fake.settings = [["AAPL", "", "주식", 0.1, 180, TODAY - 1]];
  const save = writer(fake);
  const row = ["AAPL", null, "주식", 0.1, 150];
  // Another price typed on the sheet, or only its day changed.
  expect(await save.price("AAPL", { row, day: TODAY - 1 }, 200, TODAY)).toEqual(
    { state: "changed", price: 180 },
  );
  expect(
    await save.price(
      "AAPL",
      { row: [...row.slice(0, 4), 180], day: TODAY - 2 },
      200,
      TODAY,
    ),
  ).toEqual({ state: "changed", price: 180 });
  // A row for the code came since the read, or the one read went.
  expect(await save.price("AAPL", {}, 200, TODAY)).toEqual({
    state: "changed",
    price: 180,
  });
  expect(await save.price("MSFT", { row: ["MSFT"] }, 200, TODAY)).toEqual({
    state: "changed",
    price: null,
  });
  expect(fake.writes).toHaveLength(0);
});

test("clearing empties the price and its day; with no row nothing is sent", async () => {
  const fake = new FakeSheets();
  fake.settings = [["AAPL", "", "주식", 0.1, 180, TODAY]];
  const shown = { row: ["AAPL", null, "주식", 0.1, 180], day: TODAY };
  expect(await writer(fake).price("AAPL", shown, null, TODAY)).toMatchObject({
    state: "priced",
    index: 0,
  });
  expect(batched(fake)).toEqual([
    ["'종목'!E4", ""],
    ["'종목'!F4", ""],
  ]);
  expect(fake.settings[0]).toEqual(["AAPL", "", "주식", 0.1, "", ""]);
  const none = new FakeSheets();
  expect(await writer(none).price("MSFT", {}, null, TODAY)).toEqual({
    state: "priced",
    differs: [],
  });
  expect(none.writes).toHaveLength(0);
});

test("a sheet before the date's name takes the price alone", async () => {
  const fake = new FakeSheets();
  fake.dated = false;
  fake.settings = [settingsRow("AAPL")];
  const shown = { row: ["AAPL", null, "주식", 0.1] };
  expect(await writer(fake).price("AAPL", shown, 150, TODAY)).toEqual({
    state: "priced",
    index: 0,
    differs: [],
  });
  expect(batched(fake)).toEqual([["'종목'!E4", 150]]);
  expect(fake.formats).toHaveLength(0);
});

test("a date written takes its cell's date format first, and nothing else's", async () => {
  // Decided 2026-12-11: a sheet was seen holding the date column "Automatic".
  const fake = new FakeSheets();
  fake.settings = [settingsRow("AAPL"), settingsRow("MSFT")];
  const shown = { row: ["MSFT", null, "주식", 0.1] };
  await writer(fake).price("MSFT", shown, 150, TODAY);
  expect(fake.formats).toHaveLength(1);
  expect(JSON.parse(fake.formats[0]?.body ?? "{}")).toEqual({
    requests: [
      {
        repeatCell: {
          // F5 alone: the price's E5 keeps its own format.
          range: {
            sheetId: 2,
            startRowIndex: 4,
            endRowIndex: 5,
            startColumnIndex: 5,
            endColumnIndex: 6,
          },
          cell: {
            userEnteredFormat: {
              numberFormat: { type: "DATE", pattern: "yyyy-mm-dd" },
            },
          },
          fields: "userEnteredFormat.numberFormat",
        },
      },
    ],
  });
  // Before the values.
  const order = fake.requests.map((r) =>
    r.url.includes("values:batchUpdate")
      ? "values"
      : fake.formats.includes(r)
        ? "format"
        : "",
  );
  expect(order.filter(Boolean)).toEqual(["format", "values"]);
});

test("a cleared date, and a save that writes nothing, send no format", async () => {
  const clear = new FakeSheets();
  clear.settings = [["AAPL", "", "주식", 0.1, 150, 46000]];
  await writer(clear).price(
    "AAPL",
    { row: ["AAPL", null, "주식", 0.1, 150], day: 46000 },
    null,
    TODAY,
  );
  expect(clear.writes).toHaveLength(1);
  expect(clear.formats).toHaveLength(0);
  // Changed on the sheet since it was shown.
  const changed = new FakeSheets();
  changed.settings = [["AAPL", "", "주식", 0.1, 200]];
  expect(
    await writer(changed).price(
      "AAPL",
      { row: ["AAPL", null, "주식", 0.1, 150] },
      180,
      TODAY,
    ),
  ).toMatchObject({ state: "changed" });
  // A formula in the date cell.
  const formula = new FakeSheets();
  formula.settings = [["AAPL", "", "주식", 0.1, 150, 46000]];
  formula.settingsFormulas.set(0, ["AAPL", "", "주식", 0.1, 150, "=TODAY()"]);
  expect(
    await writer(formula).price(
      "AAPL",
      { row: ["AAPL", null, "주식", 0.1, 150], day: 46000 },
      180,
      TODAY,
    ),
  ).toMatchObject({ state: "formula" });
  for (const fake of [changed, formula]) {
    expect(fake.formats).toHaveLength(0);
    expect(fake.writes).toHaveLength(0);
  }
});

test("a format refused writes no price, and says nothing was sent", async () => {
  const fake = new FakeSheets();
  fake.settings = [settingsRow("AAPL")];
  const fetch = fake.fetch;
  fake.fetch = async (url, init) =>
    /\/spreadsheets\/[^/]+:batchUpdate/.test(url)
      ? new Response("{}", { status: 403 })
      : fetch(url, init);
  const said = await writer(fake).price(
    "AAPL",
    { row: ["AAPL", null, "주식", 0.1] },
    150,
    TODAY,
  );
  expect(said).not.toHaveProperty("written");
  expect(["priced", "changed", "formula"]).not.toContain(said.state);
  expect(fake.writes).toHaveLength(0);
});

test("a price is read back, and with no blank row none is written", async () => {
  const fake = new FakeSheets();
  fake.settings = [settingsRow("AAPL")];
  fake.afterBatch = () => {
    (fake.settings[0] ?? [])[4] = 999;
  };
  const shown = { row: ["AAPL", null, "주식", 0.1] };
  expect(await writer(fake).price("AAPL", shown, 150, TODAY)).toEqual({
    state: "priced",
    index: 0,
    differs: ["E4"],
  });
  const full = new FakeSheets();
  full.settings = Array.from({ length: 200 }, (_, r) => settingsRow(`C${r}`));
  expect(await writer(full).price("NEW", {}, 150, TODAY)).toEqual({
    state: "full",
  });
  expect(full.writes).toHaveLength(0);
});

test("no price at or below 0, nor of another version, is written", async () => {
  const fake = new FakeSheets();
  const save = writer(fake);
  expect(await save.price("AAPL", {}, 0, TODAY)).toEqual({ state: "failed" });
  expect(await save.price("AAPL", {}, -5, TODAY)).toEqual({ state: "failed" });
  expect(await save.price("AAPL", {}, 5, 0)).toEqual({ state: "failed" });
  expect(await save.price("AAPL", {}, Number.POSITIVE_INFINITY, TODAY)).toEqual(
    { state: "failed" },
  );
  expect(await save.price(" ", {}, 5, TODAY)).toEqual({ state: "failed" });
  fake.version = contract.version + 1;
  expect(await save.price("AAPL", {}, 5, TODAY)).toMatchObject({
    state: "other",
  });
  expect(fake.writes).toHaveLength(0);
  const busy = writer(new FakeSheets());
  const first = busy.save(typed);
  expect(await busy.price("AAPL", {}, 5, TODAY)).toEqual({ state: "saving" });
  await first;
});

test("a save changed after the sheet's sentence changes that row and says saved", async () => {
  const fake = new FakeSheets();
  const save = writer(fake);
  const sheet = {
    read: async (): Promise<Read> => ({
      state: "read",
      values: { owl_trade_checks: [["보유보다 100 USD 더 뺌"]] },
    }),
  };
  const out = (currency: string): Value[] => [
    46366,
    null,
    null,
    null,
    "출금",
    null,
    currency,
    null,
    100,
    null,
    null,
    "test1",
  ];
  const first = await saveTrade(save, sheet, out("USD"));
  expect(first).toMatchObject({ state: "saved", said: { level: "plain" } });
  const id = first.state === "saved" ? first.id : undefined;
  expect(await saveTrade(save, sheet, out("KRW"), id)).toMatchObject({
    state: "saved",
    id,
  });
  expect(fake.rows).toHaveLength(1);
  expect(fake.rows[0]?.[6]).toBe("KRW");
});

// Saved trades watched on a phone of its own, the clock at 10 unless a test
// moves it; the check a few seconds after each save waits in `later` until a
// test runs it.
function watching(fake: FakeSheets) {
  const clock = { at: 10 };
  const save = writer(fake);
  const sheet = {
    read: async (): Promise<Read> => ({ state: "read", values: {} }),
  };
  const items = new Map<string, string>();
  const phone = () => ({
    getItem: (key: string) => items.get(key) ?? null,
    setItem: (key: string, value: string) => void items.set(key, value),
  });
  const missing = openMissing({
    sheet: "sheet-id",
    kept: openUnsaved(phone),
    save: (row, earlier) => saveTrade(save, sheet, row, earlier),
    check: (ids) => save.check(ids),
    later: (run, ms) => void later.push({ run, ms }),
    changed: () => {},
    now: () => clock.at,
  });
  const later: { run: () => Promise<void>; ms: number }[] = [];
  const saved = async () => {
    const done = await saveTrade(save, sheet, typed);
    if (done.state !== "saved") throw new Error(done.state);
    missing.saved(typed, done.id);
    return done.id;
  };
  return { missing, saved, phone, later, clock };
}

test("a trade edited while watched is asked about with its new cells; one not watched is not", async () => {
  const fake = new FakeSheets();
  const { missing, saved, phone, clock } = watching(fake);
  const row = [...typed].with(3, "tAAAAAAA1").with(8, 250);
  missing.edited(row, "tAAAAAAA1");
  expect(openUnsaved(phone).list("sheet-id")).toEqual([]);
  const id = await saved();
  missing.edited(row.with(3, id).with(1, 7), id.toLowerCase());
  clock.at += 1;
  missing.read([], clock.at);
  // Added again, it gets an ID of its own, and no hidden Order.
  expect(missing.list()).toMatchObject([
    { cells: [...typed].with(3, null).with(1, null).with(8, 250) },
  ]);
});

test("a trade saved and then deleted is never asked about as missing", async () => {
  const fake = new FakeSheets();
  const { missing, saved, phone, later, clock } = watching(fake);
  const id = await saved();
  const other = await saved();
  fake.rows = [];
  // A read may see the row gone before the delete has answered.
  clock.at += 1;
  missing.read([], clock.at);
  expect(missing.list()).toHaveLength(2);
  missing.deleted(id.toLowerCase());
  expect(missing.list()).toMatchObject([{ id: other }]);
  expect(openUnsaved(phone).list("sheet-id")).toMatchObject([{ id: other }]);
  clock.at += CHECK_MS;
  for (const { run } of later) await run();
  expect(missing.list()).toMatchObject([{ id: other }]);
});

test("a few seconds after a save, the check asks about a trade the sheet lost", async () => {
  const fake = new FakeSheets();
  const { missing, saved, phone, later, clock } = watching(fake);
  const id = await saved();
  expect(later.map(({ ms }) => ms)).toEqual([CHECK_MS]);
  // The sheet answers the check with trouble: nothing is said.
  clock.at += CHECK_MS;
  fake.rows[0] = [];
  fake.statuses = [500];
  await later[0]?.run();
  expect(missing.list()).toEqual([]);
  // Lost before the next save's check: that check asks about it, writing
  // nothing; the trade it holds stays watched, not confirmed so soon.
  await saved();
  clock.at += CHECK_MS;
  await later[1]?.run();
  expect(missing.list()).toMatchObject([{ id, cells: typed }]);
  expect(fake.writes).toHaveLength(2);
  expect(openUnsaved(phone).list("sheet-id")).toHaveLength(2);
  // A trade saved under five seconds before a check waits for its own: lost
  // at once, it is not asked about yet.
  clock.at += CHECK_MS - 1;
  await saved();
  fake.rows[1] = [];
  clock.at += 1;
  await later[0]?.run();
  expect(missing.list()).toMatchObject([{ id }]);
  expect(missing.list()).toHaveLength(1);
  // Saved again under its ID (the form's change): its old question goes.
  missing.saved(typed, id);
  expect(missing.list()).toEqual([]);
});

test("a saved trade the sheet lost is asked about; no writes nothing and forgets it", async () => {
  const fake = new FakeSheets();
  const { missing, saved, phone } = watching(fake);
  await saved();
  await saved();
  // Someone clears the first row.
  fake.rows[0] = [];
  // Closed and opened again before a read: both are still watched.
  expect(openUnsaved(phone).list("sheet-id")).toHaveLength(2);
  missing.read(fake.rows, 10 + CONFIRM_MS);
  expect(missing.list()).toMatchObject([{ cells: typed }]);
  const [{ key = "" } = {}] = missing.list();
  missing.drop(key);
  expect(missing.list()).toEqual([]);
  expect(fake.writes).toHaveLength(2);
  // The one the read held is confirmed, and the dropped one forgotten.
  expect(openUnsaved(phone).list("sheet-id")).toEqual([]);
});

test("a read asked after the save tells a missing trade; yes saves it with a new ID", async () => {
  const fake = new FakeSheets();
  const { missing, saved } = watching(fake);
  const id = await saved();
  fake.rows[0] = [];
  // A read asked before the save was answered may not hold it yet.
  missing.read(fake.rows, 10);
  expect(missing.list()).toEqual([]);
  missing.read(fake.rows, 11);
  const [{ key = "" } = {}] = missing.list();
  await missing.add(key);
  expect(missing.list()).toMatchObject([{ done: { state: "saved" } }]);
  const again = fake.rows[0]?.[3];
  expect(again).toMatch(ID);
  expect(again).not.toBe(id);
  expect(fake.rows[0]?.slice(4)).toEqual(typed.slice(4).map(sent));
  // The line goes with the screen. A read just after the save holding the
  // new ID confirms nothing: the row lost after it is still asked about.
  missing.seen();
  missing.read(fake.rows, 11);
  expect(missing.list()).toEqual([]);
  missing.read([], 12);
  expect(missing.list()).toMatchObject([{ cells: typed }]);
  // A read a minute after the save holding it confirms it: nothing is asked.
  missing.read(fake.rows, 10 + CONFIRM_MS);
  missing.read([], 11 + CONFIRM_MS);
  expect(missing.list()).toEqual([]);
});

const RATE_DAY = 46000;
const USD = { index: 1, rate: 1380.5, code: "USD" };
const JPY = { index: 3, rate: 9.1, code: "JPY" };

test("rates are kept in one request: the rate a number, the code a text, the day a day number, on their currency's row", async () => {
  const fake = new FakeSheets();
  expect(await writer(fake).rates([USD, JPY], RATE_DAY)).toEqual({
    state: "rated",
  });
  // The currency table's rows start on row 5: USD is on row 6, JPY on row 8;
  // EUR's row 7 is untouched.
  expect([...fake.currencyCells]).toEqual([
    ["X6", 1380.5],
    ["Y6", "USD"],
    ["AC6", RATE_DAY],
    ["X8", 9.1],
    ["Y8", "JPY"],
    ["AC8", RATE_DAY],
  ]);
  expect(fake.writes).toHaveLength(1);
  expect(fake.writes[0]?.url).toContain("values:batchUpdate");
  expect(JSON.parse(fake.writes[0]?.body ?? "").valueInputOption).toBe("RAW");
});

test("each day written takes its cell's date format first; a refused format writes nothing", async () => {
  const fake = new FakeSheets();
  await writer(fake).rates([USD, JPY], RATE_DAY);
  const [format, ...others] = fake.formats;
  expect(others).toEqual([]);
  const cells = JSON.parse(format?.body ?? "").requests.map(
    (r: {
      repeatCell: {
        range: {
          sheetId: number;
          startRowIndex: number;
          startColumnIndex: number;
        };
        cell: unknown;
      };
    }) => [
      r.repeatCell.range.sheetId,
      r.repeatCell.range.startRowIndex,
      r.repeatCell.range.startColumnIndex,
      r.repeatCell.cell,
    ],
  );
  const date = {
    userEnteredFormat: {
      numberFormat: { type: "DATE", pattern: "yyyy-mm-dd" },
    },
  };
  expect(cells).toEqual([
    [3, 5, 28, date],
    [3, 7, 28, date],
  ]);
  // The format is asked before the values: a refusal leaves the sheet as it was.
  const refused = new FakeSheets();
  refused.statuses = [0, 0, 400];
  expect(await writer(refused).rates([USD], RATE_DAY)).toEqual({
    state: "failed",
  });
  expect(refused.currencyCells.size).toBe(0);
});

test("a sheet without the day's name gets rate and code only, and no format", async () => {
  const fake = new FakeSheets();
  fake.rateDates = false;
  expect(await writer(fake).rates([USD], RATE_DAY)).toEqual({ state: "rated" });
  expect([...fake.currencyCells.keys()]).toEqual(["X6", "Y6"]);
  expect(fake.formats).toHaveLength(0);
});

test("a sheet of another contract version gets no rate", async () => {
  const fake = new FakeSheets();
  fake.version = contract.version + 1;
  expect(await writer(fake).rates([USD], RATE_DAY)).toEqual({
    state: "other",
    sheet: contract.version + 1,
    app: contract.version,
  });
  expect(fake.writes).toHaveLength(0);
  expect(fake.formats).toHaveLength(0);
});

test("trouble after the values were sent says they may have landed; one running save holds it back", async () => {
  const fake = new FakeSheets();
  // The place, the version, the format, then the values.
  fake.statuses = [0, 0, 0, 500];
  expect(await writer(fake).rates([USD], RATE_DAY)).toEqual({
    state: "failed",
    written: true,
  });
  const busy = new FakeSheets();
  const save = writer(busy);
  const first = save.save(typed);
  expect(await save.rates([USD], RATE_DAY)).toEqual({ state: "saving" });
  await first;
  expect(busy.currencyCells.size).toBe(0);
});

test("a rate that is not above 0, a day that is not a day, a row outside the name or a blank code is refused: failed, nothing written", async () => {
  const fake = new FakeSheets();
  const rates = writer(fake).rates;
  for (const [rows, day] of [
    [[{ ...USD, rate: 0 }], RATE_DAY],
    [[{ ...USD, rate: Number.NaN }], RATE_DAY],
    [[USD], 0],
    [[USD], 1.5],
    [[{ ...USD, index: 12 }], RATE_DAY],
    [[{ ...USD, index: 0 }], RATE_DAY],
    [[{ ...USD, code: " " }], RATE_DAY],
  ] as const) {
    expect(await rates(rows, day)).toEqual({ state: "failed" });
  }
  expect(fake.writes).toHaveLength(0);
  expect(fake.formats).toHaveLength(0);
});

test("no Sheets cell write outside this module", () => {
  const files = readdirSync("src", { recursive: true, withFileTypes: true });
  const code = files.filter((f) => f.isFile() && !/\.test\./.test(f.name));
  const path = (f: (typeof code)[number]) => `${f.parentPath}/${f.name}`;
  expect(code.map(path)).toContain("src/zone.ts");
  // Every way the Sheets API changes cells; reading by `values:batchGet…` is
  // allowed.
  const writes =
    /\/values\/|\/values:(?!batchGet)|:append|:clear|batchClear|updateCells|appendCells|pasteData|repeatCell|findReplace|copyPaste|cutPaste|sortRange|["'`]PUT["'`]/;
  // The files of the module that hold a cell write: each must hold one, so a
  // file left on this list after its writes move on fails here.
  const writers = [
    "src/write.ts",
    "src/writeEdit.ts",
    "src/writeIds.ts",
    "src/writeNames.ts",
  ];
  for (const writer of writers) {
    expect(readFileSync(writer, "utf8")).toMatch(writes);
  }
  for (const file of code) {
    if (writers.includes(path(file))) continue;
    const source = readFileSync(path(file), "utf8");
    expect(source).not.toMatch(writes);
    // zone.ts' `batchUpdate` sets the time zone, a property, not a cell (#167).
    // writeSave.ts' is the block's growth (#183), the one row insertion the
    // test above holds to a single `insertDimension`: its one `batchUpdate`
    // is allowed, and it still may not match `writes` above.
    if (path(file) === "src/writeSave.ts") {
      expect(source.match(/batchUpdate/g)).toHaveLength(1);
    } else if (path(file) !== "src/zone.ts") {
      expect(source).not.toContain("batchUpdate");
    }
  }
});

// A trade typed into the sheet by hand: no ID, empty cells as Google gives them.
const byHand = (amount: number) =>
  trade("").map((cell, c) => (c === 8 ? amount : (cell ?? "")));

test("trades typed by hand get distinct new IDs in one request", async () => {
  const fake = new FakeSheets();
  fake.rows = [byHand(1), [], byHand(2), byHand(3), trade("tAAAAAAA5")];
  const before = fake.rows.map((row) => [...row]);
  const done = await writer(fake).fillIds();
  expect(fake.writes).toHaveLength(1);
  expect(fake.writes[0]?.url).toContain("values:batchUpdate");
  const ids = [0, 2, 3].map((r) => fake.rows[r]?.[3]);
  for (const id of ids) expect(id).toMatch(ID);
  expect(new Set([...ids, "tAAAAAAA5"]).size).toBe(4);
  // Every other cell is as it was, and the empty row stays empty.
  for (const r of [0, 2, 3]) {
    expect(fake.rows[r]?.filter((_, c) => c !== 3)).toEqual(
      before[r]?.filter((_, c) => c !== 3),
    );
  }
  expect(fake.rows[1]).toEqual([]);
  expect(fake.rows[4]).toEqual(before[4]);
  expect(done).toEqual({
    state: "ided",
    given: [0, 2, 3].map((index, i) => ({ index, id: ids[i] })),
    taken: [],
    moved: [],
    formulas: [],
  });
});

test("a new ID repeats none in the sheet, case aside, nor one just made", async () => {
  const fake = new FakeSheets();
  fake.rows = [trade("T00000000"), byHand(1), byHand(2)];
  const at = (n: number) => Array(8).fill(n / 32);
  const clock = {
    ...clockOf(),
    random: draws(...at(0), ...at(1), ...at(1), ...at(2)),
  };
  const done = await writer(fake, clock).fillIds();
  expect(fake.rows.map((row) => row[3])).toEqual([
    "T00000000",
    "t11111111",
    "t22222222",
  ]);
  expect(done).toMatchObject({ state: "ided", moved: [] });
});

test("an ID cell filled between the read and the write keeps its value", async () => {
  const fake = new FakeSheets();
  fake.rows = [byHand(1), byHand(2)];
  // Read 1 is the trades, 2 their formulas: then someone types an ID.
  fake.afterRead = (n) => {
    if (n === 2) fake.rows[0] = trade("tTYPED000").map((c) => c ?? "");
  };
  const done = await writer(fake).fillIds();
  expect(fake.rows[0]?.[3]).toBe("tTYPED000");
  expect(fake.rows[1]?.[3]).toMatch(ID);
  expect(done).toEqual({
    state: "ided",
    given: [{ index: 1, id: fake.rows[1]?.[3] }],
    taken: [0],
    moved: [],
    formulas: [],
  });
});

test("an ID landing off the row it was made for is named, not repaired", async () => {
  const fake = new FakeSheets();
  fake.rows = [byHand(1), []];
  // After the write's own fresh read, a sort moves the trade down a row.
  fake.afterRead = (n) => {
    if (n === 3) fake.rows = [[], byHand(1)];
  };
  const done = await writer(fake).fillIds();
  const id = fake.rows[0]?.[3];
  expect(id).toMatch(ID);
  expect(fake.rows[1]?.[3]).toBe("");
  expect(fake.writes).toHaveLength(1);
  expect(done).toEqual({
    state: "ided",
    given: [],
    taken: [],
    moved: [{ index: 0, id }],
    formulas: [],
  });
});

test("an ID cell holding a formula is kept and named", async () => {
  const fake = new FakeSheets();
  // One formula shows nothing, one shows an ID.
  fake.rows = [byHand(1), trade("tFORMULA1").map((c) => c ?? ""), byHand(3)];
  fake.formulas.set(0, '=""');
  fake.formulas.set(1, '=UPPER("tformula1")');
  const done = await writer(fake).fillIds();
  expect(fake.rows[0]?.[3]).toBe("");
  expect(fake.rows[2]?.[3]).toMatch(ID);
  expect(done).toMatchObject({ state: "ided", formulas: [0, 1], moved: [] });
});

test("a formula sorted onto a chosen row before the write is kept", async () => {
  const fake = new FakeSheets();
  fake.rows = [byHand(1), byHand(2)];
  fake.formulas.set(0, '=""');
  // After the first read, a sort swaps the rows: the formula is on row 1 now.
  fake.afterRead = (n) => {
    if (n !== 1) return;
    fake.rows = [byHand(2), byHand(1)];
    fake.formulas = new Map([[1, '=""']]);
  };
  const done = await writer(fake).fillIds();
  expect(fake.rows[1]?.[3]).toBe("");
  expect(fake.writes).toEqual([]);
  expect(done).toMatchObject({ state: "ided", given: [], taken: [1] });
});

// `rows` as one formula in A5 fills them, as far as its `columns`: every other
// cell of its area is empty as typed.
function spillFromA5(fake: FakeSheets, rows: unknown[][], columns = 12) {
  fake.rows = rows;
  rows.forEach((_, r) => {
    for (const c of "ABCDEFGHIJKL".slice(0, columns)) {
      fake.typedAs.set(`${c}${r + 5}`, "");
    }
  });
  fake.typedAs.set("A5", "={Other!A2:L}");
}

test("a formula filling the ID column keeps its cells, the blank ones too", async () => {
  const fake = new FakeSheets();
  // D5's formula shows nothing on row 6 and an ID on row 7.
  fake.rows = [byHand(1), byHand(2), byHand(3)];
  fake.rows[2]?.splice(3, 1, "t7");
  fake.formulas.set(0, '=ARRAYFORMULA(IF(C5:C="ISA","t"&ROW(C5:C),""))');
  fake.typedAs.set("D7", "");
  const done = await writer(fake).fillIds();
  expect(fake.writes).toEqual([]);
  expect(done).toMatchObject({ state: "ided", given: [], formulas: [0] });
});

test("a row one formula fills, its blank ID cell included, gets no ID", async () => {
  const fake = new FakeSheets();
  // The formula's own row shows only a date: an ID there would turn the whole
  // area into an error.
  spillFromA5(fake, [[46000, "", "", ""], byHand(2)]);
  const done = await writer(fake).fillIds();
  expect(fake.writes).toEqual([]);
  expect(done).toMatchObject({ state: "ided", given: [], moved: [] });
});

test("a trade typed under a formula's rows gets an ID, the rows none", async () => {
  const fake = new FakeSheets();
  spillFromA5(fake, [byHand(1), byHand(2)]);
  fake.rows.push(byHand(3));
  const done = await writer(fake).fillIds();
  expect(fake.rows.map((row) => row[3])).toEqual([
    "",
    "",
    expect.stringMatching(ID),
  ]);
  expect(done).toMatchObject({ given: [{ index: 2 }], moved: [] });
});

test("a formula filling only the dates leaves typed trades their IDs", async () => {
  const fake = new FakeSheets();
  spillFromA5(fake, [byHand(1), byHand(2)], 1);
  await writer(fake).fillIds();
  for (const row of fake.rows) expect(row[3]).toMatch(ID);
});

test("a trade typed under the last one gets an ID; one under the block none", async () => {
  const fake = new FakeSheets();
  fake.size = 3;
  // Row 1 is under the last trade, inside the block; row 3 is past its end.
  fake.rows = [trade("tAAAAAAA1"), byHand(2), [], byHand(4)];
  const done = await writer(fake).fillIds();
  expect(fake.rows[1]?.[3]).toMatch(ID);
  expect(fake.rows[3]?.[3]).toBe("");
  expect(done).toMatchObject({ state: "ided", moved: [] });
});

test("a sheet of another version gets no ID", async () => {
  const fake = new FakeSheets();
  fake.version = contract.version + 1;
  fake.rows = [byHand(1)];
  expect(await writer(fake).fillIds()).toEqual({
    state: "other",
    sheet: contract.version + 1,
    app: contract.version,
  });
  expect(fake.writes).toEqual([]);
});

// A trade row as Google gives it back: empty cells as "".
const held = (id: string, amount = 100) =>
  trade(id).map((cell, c) => (c === 8 ? amount : (cell ?? "")));

// `splitIds` given the trades as the app showed them: by default, as they are.
const split = (fake: FakeSheets, shown = fake.rows) =>
  writer(fake).splitIds(shown.map((row) => shownOf(row as Value[])));

test("of two rows sharing an ID the first keeps it, the second gets a new one", async () => {
  const fake = new FakeSheets();
  fake.rows = [held("tAAAAAAA1", 1), held("tBBBBBBB2"), held("taaaaaaa1", 2)];
  const done = await split(fake);
  const id = fake.rows[2]?.[3];
  expect(id).toMatch(ID);
  expect(String(id).toUpperCase()).not.toBe("TAAAAAAA1");
  expect(fake.rows.map((row) => row[3])).toEqual([
    "tAAAAAAA1",
    "tBBBBBBB2",
    id,
  ]);
  // Only the ID cell is written, in one request; the next read finds each once.
  expect(fake.writes).toHaveLength(1);
  expect(fake.rows[2]).toEqual(held(String(id), 2));
  expect(done).toEqual({
    state: "split",
    given: [{ index: 2, id }],
    changed: [],
    moved: [],
    outside: [],
    formulas: [],
    first: 5,
  });
});

test("three rows sharing an ID get two new IDs in one request", async () => {
  const fake = new FakeSheets();
  fake.rows = [
    held("tAAAAAAA1", 1),
    held("tAAAAAAA1", 2),
    held("tAAAAAAA1", 3),
  ];
  const done = await split(fake);
  const ids = fake.rows.map((row) => String(row[3]).toUpperCase());
  expect(ids[0]).toBe("TAAAAAAA1");
  expect(new Set(ids).size).toBe(3);
  expect(fake.writes).toHaveLength(1);
  expect(done).toMatchObject({ state: "split", changed: [], moved: [] });
  expect(done.state === "split" && done.given.map((g) => g.index)).toEqual([
    1, 2,
  ]);
});

test("a copy, or its first row, changed since the app's read gets nothing", async () => {
  const fake = new FakeSheets();
  const shown = [held("tAAAAAAA1", 1), held("tAAAAAAA1", 2)];
  // Since the app's read, someone changed the copy's amount.
  fake.rows = [shown[0] ?? [], held("tAAAAAAA1", 9)];
  const done = await split(fake, shown);
  expect(fake.writes).toEqual([]);
  expect(fake.rows[1]?.[3]).toBe("tAAAAAAA1");
  expect(done).toEqual({
    state: "split",
    given: [],
    changed: [1],
    moved: [],
    outside: [],
    formulas: [],
    first: 5,
  });
  // Or the row keeping the ID: emptied, the copy would take it away.
  fake.rows = [[], shown[1] ?? []];
  fake.rows[0] = ["", "", "", "tAAAAAAA1"];
  expect(await split(fake, shown)).toMatchObject({ changed: [1] });
  expect(fake.writes).toEqual([]);
});

test("an ID landing off the copy it was made for is named, not repaired", async () => {
  const fake = new FakeSheets();
  fake.rows = [held("tAAAAAAA1", 1), held("tAAAAAAA1", 2)];
  // Once the ID is written, someone types over the copy's amount.
  fake.afterBatch = () => {
    fake.rows[1] = [...(fake.rows[1] ?? [])];
    (fake.rows[1] as unknown[])[8] = 7;
  };
  const done = await split(fake);
  const id = fake.rows[1]?.[3];
  expect(done).toEqual({
    state: "split",
    given: [],
    changed: [],
    moved: [{ index: 1, id }],
    outside: [],
    formulas: [],
    first: 5,
  });
});

test("a copy below the block is named, never written, with the block's first row", async () => {
  const fake = new FakeSheets();
  fake.size = 2;
  fake.rows = [held("tAAAAAAA1", 1), [], held("tAAAAAAA1", 3)];
  // The block starts on the sheet's row 5, so the copy is on its row 7.
  expect(await split(fake)).toEqual({
    state: "split",
    given: [],
    changed: [],
    moved: [],
    outside: [2],
    formulas: [],
    first: 5,
  });
  expect(fake.writes).toEqual([]);
});

test("a copy whose ID cell holds a formula is named; a plain copy of one is split", async () => {
  const fake = new FakeSheets();
  // Row 1's formula shows row 0's ID: the read module sees it twice.
  fake.rows = [held("tCCCCCCC3", 1), held("tCCCCCCC3", 2)];
  fake.formulas.set(1, "=D5");
  expect(await split(fake)).toMatchObject({ given: [], formulas: [1] });
  expect(fake.writes).toEqual([]);
  // The other way round: the plain row is the copy, and gets its own.
  fake.formulas = new Map([[0, '="tCCCCCCC3"']]);
  expect(await split(fake)).toMatchObject({ formulas: [], moved: [] });
  expect(fake.rows[1]?.[3]).toMatch(ID);
  expect(fake.rows[1]?.[3]).not.toBe("tCCCCCCC3");
});

test("a sheet of another version gets no copy split", async () => {
  const fake = new FakeSheets();
  fake.version = contract.version + 1;
  fake.rows = [held("tAAAAAAA1", 1), held("tAAAAAAA1", 2)];
  expect(await split(fake)).toMatchObject({ state: "other" });
  expect(fake.writes).toEqual([]);
});

test("trouble after the new IDs were sent says they may have landed", async () => {
  const fake = new FakeSheets();
  fake.rows = [held("tAAAAAAA1", 1), held("tAAAAAAA1", 2)];
  fake.afterBatch = () => fake.statuses.push(500);
  expect(await split(fake)).toEqual({ state: "failed", written: true });
});

// The one row insertion is the block's growth (#183), counted by its own test.
test("the module has no append, other insert or back-off of its own", () => {
  const text = readFileSync(new URL("./write.ts", import.meta.url), "utf8");
  for (const word of [
    "append",
    "OVERWRITE",
    "INSERT_ROWS",
    "appendDimension",
    "429",
    "sleep",
    "setTimeout",
  ]) {
    expect(text).not.toContain(word);
  }
});
