import { expect, test } from "vitest";
import type { Value } from "./sheets";
import { readTrades, type Sorting, sharedTrades } from "./trades";

// A row of `owl_trades`, twelve columns (A to L): date, order, account, ID,
// type, code, currency, quantity, amount, fee, to account, note.
const trade = (
  date: Value,
  code: string,
  more: { order?: Value; kind?: string } = {},
): Value[] => [
  date,
  more.order ?? null,
  "Main",
  null,
  more.kind ?? "Buy",
  code,
  "USD",
  3,
  360,
  null,
  null,
  null,
];
const EMPTY: Value[] = Array.from({ length: 12 }, () => null);
// The trades of a sheet whose base is the won, as the batched read gives them.
const listed = (
  rows: Value[][],
  sorting: Sorting,
  language: "en" | "ko" = "en",
) => {
  const got = readTrades(
    { owl_base_currency: [["KRW"]], owl_trades: rows },
    sorting,
    language,
  );
  if (!Array.isArray(got)) throw new Error(`no list: ${got}`);
  return got;
};
const codes = (rows: Value[][], sorting: Sorting) =>
  listed(rows, sorting).map((t) => t.code);

// A trade holding this ID (#171).
const withId = (id: string, code: string, date: Value = 46000) =>
  Object.assign(trade(date, code), { 3: id });

test("rows sharing an ID, case aside, are marked not editable; the others not", () => {
  const rows = [
    withId("tAAAAAAA1", "A"),
    withId("tBBBBBBB2", "B"),
    withId("taaaaaaa1", "C"),
    trade(46000, "D"),
    trade(46000, "E"),
  ];
  const marks = listed(rows, "oldest").map((t) => [t.code, t.shared]);
  expect(marks).toEqual([
    ["A", true],
    ["B", undefined],
    ["C", true],
    ["D", undefined],
    ["E", undefined],
  ]);
});

test("the trades sharing an ID are named in row order, by date, type and code", () => {
  const rows = [
    withId("tBBBBBBB2", "B", 46010),
    withId("tAAAAAAA1", "A", 46020),
    withId("tBBBBBBB2", "B2", 46000),
    withId("tAAAAAAA1", "A", 46020),
    withId("tCCCCCCC3", "C"),
  ];
  const named = (language: "en" | "ko") =>
    sharedTrades(
      { owl_base_currency: [["KRW"]], owl_trades: rows },
      language,
    ).trades.map(({ date, kind, code }) => [date, kind, code]);
  expect(named("en")).toEqual([
    [46010, "Buy", "B"],
    [46020, "Buy", "A"],
    [46000, "Buy", "B2"],
    [46020, "Buy", "A"],
  ]);
  expect(named("ko")[0]).toEqual([46010, "매수", "B"]);
  const none = { trades: [], ids: 0, unsplit: [] };
  expect(sharedTrades({ owl_trades: [rows[0] ?? []] }, "en")).toEqual(none);
  expect(sharedTrades({ owl_trades: "missing" }, "en")).toEqual(none);
});

test("an ID is matched as the writer matches it: spaces count, rows that are not trades do not", () => {
  const spaced = [withId("tAAAAAAA1", "A"), withId("tAAAAAAA1 ", "B")];
  const idOnly = [withId("tAAAAAAA1", "A"), [46000, null, null, "tAAAAAAA1"]];
  for (const rows of [spaced, idOnly]) {
    expect(listed(rows, "oldest").some((t) => t.shared)).toBe(false);
    expect(sharedTrades({ owl_trades: rows }, "en").trades).toEqual([]);
  }
});

test("a sheet without the trades' name says so, apart from no trades and no read", () => {
  expect(readTrades({ owl_trades: "missing" }, "newest", "en")).toBe("missing");
  expect(readTrades({}, "newest", "en")).toBeUndefined();
  expect(listed([], "newest")).toEqual([]);
  expect(listed([EMPTY], "newest")).toEqual([]);
});

test("rows typed in any order are listed by date, newest first or oldest first", () => {
  const rows = [trade(46010, "B"), trade(46020, "C"), trade(46000, "A")];
  expect(codes(rows, "newest")).toEqual(["C", "B", "A"]);
  expect(codes(rows, "oldest")).toEqual(["A", "B", "C"]);
});

test("one day's trades without Order follow the row order, reversed newest first", () => {
  const rows = [trade(46000, "first"), trade(46000, "second")];
  expect(codes(rows, "oldest")).toEqual(["first", "second"]);
  expect(codes(rows, "newest")).toEqual(["second", "first"]);
});

test("one day's trades with Order follow it, before the day's rows without", () => {
  const rows = [
    trade(46000, "none"),
    trade(46000, "two", { order: 2 }),
    trade(46000, "one", { order: 1 }),
    // Not a whole number from 1 to 99: read as no Order, as the sheet does.
    trade(46000, "bad", { order: 100 }),
  ];
  expect(codes(rows, "oldest")).toEqual(["one", "two", "none", "bad"]);
});

test("an empty row between trades is not listed", () => {
  const blank = [...EMPTY.slice(0, 5), "  ", ...EMPTY.slice(6)];
  const rows = [trade(46000, "A"), EMPTY, blank, [], trade(46001, "B")];
  expect(codes(rows, "oldest")).toEqual(["A", "B"]);
});

// A row with only these cells, the rest empty (#354).
const only = (cells: Record<number, Value>): Value[] =>
  EMPTY.map((empty, c) => cells[c] ?? empty);

test("a row holding only a date, an ID or an Order is not listed, either way", () => {
  const rows = [
    trade(46000, "A"),
    only({ 0: 46000 }),
    only({ 3: "tAAAAAAA1" }),
    only({ 0: 46001, 1: 2, 3: "tAAAAAAA2" }),
    only({ 0: "next Monday" }),
    trade(46001, "B"),
  ];
  expect(codes(rows, "newest")).toEqual(["B", "A"]);
  expect(codes(rows, "oldest")).toEqual(["A", "B"]);
});

test("a row with any one other cell is still listed", () => {
  // Type, code, quantity, amount; and account, currency, fee, to account or
  // memo alone.
  for (const c of [4, 5, 7, 8, 2, 6, 9, 10, 11]) {
    const got = listed([only({ 0: 46000, 3: "t1", [c]: "x" })], "newest");
    expect(got).toHaveLength(1);
  }
});

test("a date cell holding text is listed last, with its text, either way", () => {
  const rows = [
    trade("next Monday", "text"),
    trade(46000, "A"),
    trade(null, "no date"),
    trade(46001, "B"),
  ];
  expect(codes(rows, "newest")).toEqual(["B", "A", "text", "no date"]);
  expect(codes(rows, "oldest")).toEqual(["A", "B", "text", "no date"]);
  expect(listed(rows, "newest").map((t) => t.date)).toEqual([
    46001,
    46000,
    "next Monday",
    "",
  ]);
});

test("a type is named in the screen's language; an unknown word as written", () => {
  const rows = [
    trade(46000, "A", { kind: "매수" }),
    trade(46001, "B", { kind: " Transfer " }),
    trade(46002, "C", { kind: "Sell currency" }),
  ];
  const say = (language: "en" | "ko") =>
    listed(rows, "oldest", language).map((t) => t.kind);
  expect(say("en")).toEqual(["Buy", "Transfer", "Sell currency"]);
  expect(say("ko")).toEqual(["매수", "Transfer", "외화 팔기"]);
});

test("a row's figures are kept as read, the amount with the row's currency", () => {
  const rows = [
    ["46000", null, "ISA", null, "Buy", "005930", "KRW", 10, 700000],
    [46001, null, null, null, "Deposit", null, null, null, "lots"],
  ];
  // The date written as text is listed after the dated row.
  expect(listed(rows, "oldest")).toEqual([
    // A blank currency is the base's.
    {
      index: 1,
      date: 46001,
      kind: "Deposit",
      quantity: null,
      amount: "lots",
      currency: "KRW",
    },
    {
      index: 0,
      date: "46000",
      kind: "Buy",
      code: "005930",
      quantity: 10,
      amount: 700000,
      currency: "KRW",
      account: "ISA",
    },
  ]);
});

test("a code the cell holds as a number is listed as written", () => {
  const rows = [[46000, null, null, null, "Buy", 5930, null, 1, 70000]];
  expect(listed(rows, "oldest")[0]?.code).toBe("5930");
});

test("a merger, spin-off or demerger row's currency cell is its old code, not a currency", () => {
  const rows = ["Merger", "스핀오프", "인적분할", "합병·종목 변경"].map(
    (kind) => [46000, null, null, null, kind, "NEW", "OLD", 5, 10],
  );
  for (const trade of listed(rows, "oldest")) {
    expect(trade.currency).toBeUndefined();
    expect(trade.code).toBe("NEW");
  }
});

test("a time of day in a date cell does not move the trade within its day", () => {
  const rows = [trade(46000.9, "late typed first"), trade(46000.1, "early")];
  expect(codes(rows, "oldest")).toEqual(["late typed first", "early"]);
});
