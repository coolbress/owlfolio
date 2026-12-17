import { expect, test } from "vitest";
import { HOLDING_NAMES, readHoldings } from "./holdings";
import { HOME_NAMES, readHome } from "./homeFigures";
import type { Value } from "./sheets";

// A row of `owl_holdings`, 38 columns (A to AL); `set` writes by position.
const row = (set: Record<number, Value>): Value[] => {
  const cells: Value[] = Array.from({ length: 38 }, () => null);
  for (const [at, value] of Object.entries(set)) cells[Number(at)] = value;
  return cells;
};
const held = (
  code: string,
  rank: number,
  more: Record<number, Value> = {},
): Value[] =>
  row({
    0: code,
    1: `${code} name`,
    2: "USD",
    5: 3,
    6: 100,
    7: 120,
    8: 0.01,
    16: 1000,
    17: 100,
    18: 0.1,
    20: 0.25,
    23: 7,
    24: 9,
    27: rank,
    ...more,
  });
const sheet = (holdings: Value[][], extra = {}) => ({
  owl_holdings: holdings,
  owl_holding_no_quote: holdings.map(() => [null] as Value[]),
  owl_ticker_settings: [],
  owl_manual_price_dates: [],
  ...extra,
});

test("only codes held now are listed: not empty slots, not sold-out codes", () => {
  const values = sheet([
    held("AAA", 1),
    row({ 27: 0 }),
    held("OLD", 0, { 5: 0, 16: 0, 27: 0 }),
    held("BBB", 2),
  ]);
  expect(readHoldings(values).map((h) => h.code)).toEqual(["AAA", "BBB"]);
});

test("the order is the rank column, whatever order the rows come in; no quote first", () => {
  const [c, a, n, b] = [
    held("C", 3),
    held("A", 1),
    held("N", 0, { 7: 0, 16: 0 }),
    held("B", 2),
  ];
  const values = sheet([c, a, n, b], {
    owl_holding_no_quote: [[null], [null], [1], [null]],
  });
  expect(readHoldings(values).map((h) => h.code)).toEqual(["N", "A", "B", "C"]);
  const shuffled = sheet([b, c, n, a], {
    owl_holding_no_quote: [[null], [null], [1], [null]],
  });
  expect(readHoldings(shuffled).map((h) => h.code)).toEqual([
    "N",
    "A",
    "B",
    "C",
  ]);
  expect(readHoldings(values)[0]?.noQuote).toBe(true);
});

// One cell changes, one figure changes.
test.each([
  [1, "name", "Renamed"],
  [16, "value", 5],
  [17, "gain", 6],
  [18, "rate", 0.5],
  [20, "weight", 0.5],
  [5, "quantity", 4],
  [6, "average", 101],
  [7, "price", 121],
  [8, "today", -0.02],
  [23, "realised", 8],
  [24, "income", 10],
] as const)("column %i alone moves %s", (at, key, value) => {
  const before = readHoldings(sheet([held("A", 1)]))[0];
  const after = readHoldings(sheet([held("A", 1, { [at]: value })]))[0];
  const changed = Object.keys(before ?? {}).filter(
    (k) =>
      JSON.stringify(before?.[k as "code"]) !==
      JSON.stringify(after?.[k as "code"]),
  );
  expect(changed).toEqual([key]);
  expect(after?.[key]).toBe(value);
});

test("an empty cell is no figure, never 0; an error value is none either", () => {
  const [h] = readHoldings(
    sheet([held("A", 1, { 24: null, 8: null, 23: "#N/A" })]),
  );
  expect(h?.income).toBeNull();
  expect(h?.today).toBeNull();
  expect(h?.realised).toBeNull();
  const [zero] = readHoldings(sheet([held("A", 1, { 24: 0 })]));
  expect(zero?.income).toBe(0);
});

test("a typed price is told by column E and dated from the settings row of its code", () => {
  const values = sheet([held("aapl", 1, { 4: 150 }), held("MSFT", 2)], {
    owl_ticker_settings: [
      ["X", null, null, null, null],
      [" AAPL ", null, null, null, 150],
    ],
    owl_manual_price_dates: [[null], [46000]],
  });
  const [typed, plain] = readHoldings(values);
  expect(typed?.manual).toEqual({ day: 46000 });
  expect(plain?.manual).toBeUndefined();
});

// #567, #568: a sheet made after the change leaves the flag empty on a typed 0;
// one made before marks it. Either way the row is a priced holding, not "no
// quote", and is not ordered first.
test.each([
  ["a new sheet", [[null], [null], [null]]],
  ["a sheet made before", [[null], [1], [1]]],
])("a typed price of 0 is a priced holding on %s", (_name, flags) => {
  const values = sheet(
    [held("A", 1), held("DEAD", 2, { 4: 0, 7: 0 }), held("N", 0, { 7: 0 })],
    { owl_holding_no_quote: flags },
  );
  const list = readHoldings(values);
  const dead = list.find((h) => h.code === "DEAD");
  expect(dead?.noQuote).toBe(false);
  expect(dead?.manual).toBeDefined();
  // Only N, flagged and with no typed price, has no quote.
  expect(list.filter((h) => h.noQuote).map((h) => h.code)).toEqual(
    flags[2]?.[0] === 1 ? ["N"] : [],
  );
  expect(list[0]?.code).toBe(flags[2]?.[0] === 1 ? "N" : "A");
});

test("a typed price shows no date where the sheet has no date name or no day", () => {
  const rows = [held("A", 1, { 4: 150 })];
  const noName = sheet(rows, { owl_manual_price_dates: "missing" });
  expect(readHoldings(noName)[0]?.manual).toEqual({});
  const noDay = sheet(rows, {
    owl_ticker_settings: [["A", null, null, null, 150]],
    owl_manual_price_dates: [[null]],
  });
  expect(readHoldings(noDay)[0]?.manual).toEqual({});
});

test("a sheet without the holdings name lists nothing", () => {
  expect(readHoldings({ owl_holdings: "missing" })).toEqual([]);
  expect(readHoldings({})).toEqual([]);
});

test("Home's figures carry the list, and the four names are asked for", () => {
  const values = sheet([held("A", 1)]);
  expect(readHome(values).holdings.map((h) => h.code)).toEqual(["A"]);
  for (const name of HOLDING_NAMES) expect(HOME_NAMES).toContain(name);
});

test("200 holdings are read and kept in rank order", () => {
  const rows = Array.from({ length: 200 }, (_, i) => held(`C${i}`, 200 - i));
  const list = readHoldings(sheet(rows));
  expect(list).toHaveLength(200);
  expect(list[0]?.code).toBe("C199");
});
