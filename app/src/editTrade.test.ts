import { expect, test } from "vitest";
import { editedRow, editStops, openRow, openTrade } from "./editTrade";
import { cannotEdit } from "./editWords";
import type { Value } from "./sheets";
import {
  type Draft,
  KINDS,
  kindWord,
  offeredKinds,
  shownFields,
} from "./trade";
import { choose, startForm } from "./tradeForm";

// A row of `owl_trades`, its cells given by their columns.
const row = (cells: Partial<Record<string, Value>>): Value[] =>
  [..."ABCDEFGHIJKL"].map((column) => cells[column] ?? null);

const ID = "tAAAAAAA1";
const BUY = row({
  A: 46037,
  B: 3,
  C: "ISA",
  D: ID,
  E: "매수",
  F: "005930",
  G: "KRW",
  H: 2.5,
  I: 1300000,
  J: 0.1,
  L: "memo",
});

// The opened row's input; fails the test when the row is read-only.
const draftOf = (cells: Value[]) => {
  const opened = openRow(cells);
  if (!("draft" in opened)) throw new Error("read-only");
  return opened.draft;
};
// Why the Buy is read-only with one cell, by its column's index, as given.
const blockedWith = (column: number, cell: Value) => {
  const opened = openRow(BUY.with(column, cell));
  return "blocked" in opened ? opened.blocked : undefined;
};

test("a trade opens with every field of its type filled", () => {
  expect(openRow(BUY)).toMatchObject({ id: ID, cells: BUY });
  expect(draftOf(BUY)).toEqual({
    kind: "buy",
    date: 46037,
    account: "ISA",
    code: "005930",
    currency: "KRW",
    quantity: "2.5",
    amount: "1300000",
    fee: "0.1",
    note: "memo",
  });
  // The read leaves out a row's empty cells at its end: twelve are given.
  expect(openRow(BUY.slice(0, 9)).cells).toEqual([
    ...BUY.slice(0, 9),
    null,
    null,
    null,
  ]);
});

test("each type opens with its own fields, in either language's word", () => {
  const at = { code: 5, currency: 6, quantity: 7, amount: 8, fee: 9 };
  for (const language of ["ko", "en"] as const) {
    for (const kind of KINDS) {
      const cells = row({ A: 46037, D: ID, E: kindWord(kind, language) });
      for (const field of shownFields(kind)) cells[at[field]] = 7;
      const draft = draftOf(cells);
      expect(draft.kind).toBe(kind);
      for (const field of shownFields(kind)) expect(draft[field]).toBe("7");
    }
  }
});

test("a split below 0 opens as a reverse split, its shares without the minus", () => {
  const split = row({ A: 46037, D: ID, E: "분할", F: "AAPL", H: -5 });
  expect(draftOf(split)).toMatchObject({ quantity: "5", reverse: true });
  expect(draftOf(split.with(7, 5)).reverse).toBeUndefined();
});

test("cells a person typed otherwise open as the form can show them", () => {
  // A number of more digits than the form reads is shown in 15.
  const long = row({ A: 46037, D: ID, E: "입금", I: 1234.5678901234567 });
  expect(draftOf(long).amount).toBe("1234.56789012346");
  // A code and an account typed as numbers are names; a time of day is left
  // out of the date, and a date that is text has no day.
  expect(
    draftOf(BUY.with(0, 46037.75).with(2, 1234).with(5, 5930)),
  ).toMatchObject({ date: 46037, account: "1234", code: "5930" });
  expect(draftOf(BUY.with(0, "next Monday")).date).toBeUndefined();
});

// The types as a Korean sheet lists them.
const KOREAN = offeredKinds(KINDS.map((kind) => kindWord(kind, "ko")));

// The cells an edit of the Buy changes, by their columns.
const changed = (patch: Partial<Draft>) =>
  Object.fromEntries(
    editedRow(BUY, { ...draftOf(BUY), ...patch }, KOREAN).flatMap((cell, c) =>
      cell === BUY[c] ? [] : [["ABCDEFGHIJKL"[c], cell]],
    ),
  );

test("a changed field changes its own cell alone", () => {
  expect(changed({})).toEqual({});
  expect(changed({ amount: "1,500" })).toEqual({ I: 1500 });
  expect(changed({ date: 46038 })).toEqual({ A: 46038 });
  expect(changed({ code: "AAPL", currency: "usd" })).toEqual({
    F: "AAPL",
    G: "USD",
  });
  expect(changed({ fee: "", note: "" })).toEqual({ J: null, L: null });
  expect(changed({ account: " IRP " })).toEqual({ C: "IRP" });
  // A Sell shows the same fields: only the sheet's word for it is new.
  expect(changed({ kind: "sell" })).toEqual({ E: "매도" });
});

test("a cell left alone stays as the sheet has it, however it was typed", () => {
  // A time of day in the date, names typed as numbers, small letters, more
  // digits than the form shows, a fee the form cannot read, and spaces.
  const odd = row({
    A: 46037.75,
    B: 2,
    C: 1234,
    D: ID,
    E: " Buy ",
    F: 5930,
    G: "usd",
    H: 1 / 3,
    I: 100,
    J: -5,
    K: " ",
    L: " memo ",
  });
  const draft = draftOf(odd);
  expect(editedRow(odd, draft, KOREAN)).toEqual(odd);
  expect(editedRow(odd, { ...draft, note: "new" }, KOREAN)).toEqual(
    odd.with(11, "new"),
  );
  // A Sell shows the same fields: their cells stay too.
  expect(editedRow(odd, { ...draft, kind: "sell" }, KOREAN)).toEqual(
    odd.with(4, "매도"),
  );
});

test("a split's shares change sign with the form's choice", () => {
  const split = row({ A: 46037, D: ID, E: "분할", F: "AAPL", H: -5 });
  const draft = draftOf(split);
  expect(editedRow(split, draft, KOREAN)).toEqual(split);
  const added = { ...draft, reverse: false };
  expect(editedRow(split, added, KOREAN)).toEqual(split.with(7, 5));
});

test("a Buy changed to a Dividend in the form empties its quantity", () => {
  // A quantity still typed is emptied too: the new type has none.
  expect(changed({ kind: "dividend" })).toEqual({ E: "배당", H: null });
  const form = { ...startForm(), draft: draftOf(BUY) };
  const { draft } = choose(form, "dividend");
  const filled = { ...draft, code: "005930", amount: "700" };
  expect(editedRow(BUY, filled, KOREAN)).toEqual(
    row({
      A: 46037,
      B: 3,
      C: "ISA",
      D: ID,
      E: "배당",
      F: "005930",
      I: 700,
      L: "memo",
    }),
  );
});

test("a number the form cannot read stops a save only where it was changed", () => {
  const stops = (cells: Value[], patch: Partial<Draft> = {}) =>
    editStops(cells, { ...draftOf(cells), ...patch }, KOREAN);
  const below = BUY.with(9, -5);
  expect(stops(below, { note: "new" })).toEqual([]);
  expect(stops(below, { fee: "-6" })).toEqual(["fee"]);
  expect(stops(below, { kind: "sell" })).toEqual([]);
  // What the type needs is asked for, empty in the sheet already or not.
  expect(stops(BUY.with(8, null), { note: "new" })).toEqual(["amount"]);
  expect(stops(BUY, { code: " " })).toEqual(["code"]);
  expect(stops(BUY.with(0, "next Monday"))).toEqual(["date"]);
  expect(stops(BUY, { kind: undefined })).toEqual(["kind"]);
});

test("a type the sheet does not list is kept, and cannot be changed to", () => {
  const kinds = offeredKinds(["매수"]);
  const sell = BUY.with(4, "매도");
  const noted = { ...draftOf(sell), note: "new" };
  expect(editStops(sell, noted, kinds)).toEqual([]);
  expect(editedRow(sell, noted, kinds)).toEqual(sell.with(11, "new"));
  const toSell = { ...draftOf(BUY), kind: "sell" } as const;
  expect(editStops(BUY, toSell, kinds)).toEqual(["kind"]);
  expect(() => editedRow(BUY, toSell, kinds)).toThrow();
});

test("a row the app cannot safely edit is read-only, with why", () => {
  expect(blockedWith(4, "합병")).toEqual({ why: "kind" });
  expect(blockedWith(4, " ")).toEqual({ why: "noKind" });
  expect(blockedWith(3, null)).toEqual({ why: "noId" });
  expect(blockedWith(3, 7)).toEqual({ why: "noId" });
  expect(blockedWith(10, "IRP")).toEqual({ why: "unused", cells: ["to"] });
  // The hidden Order is no such cell, nor is one of blank spaces.
  expect(blockedWith(1, 4)).toBeUndefined();
  expect(blockedWith(10, " ")).toBeUndefined();
  // Each cell the type does not use is named, a 0 too.
  const deposit = row({ A: 1, D: ID, E: "입금", F: "AAPL", H: 0, I: 5 });
  expect(openRow(deposit)).toMatchObject({
    blocked: { why: "unused", cells: ["code", "quantity"] },
  });
});

test("a trade whose ID another trade holds, or a formula gives, is read-only", () => {
  const deposit = row({ A: 1, D: "tB", E: "입금", I: 5 });
  const values = { owl_trades: [BUY, [], BUY.with(3, "taaaaaaa1"), deposit] };
  expect(openTrade(values, 0)).toMatchObject({ blocked: { why: "shared" } });
  expect(openTrade(values, 2)).toMatchObject({ blocked: { why: "shared" } });
  expect(openTrade(values, 3)).toHaveProperty("draft");
  expect(openTrade(values, 3, new Set(["TB"]))).toMatchObject({
    blocked: { why: "formula" },
  });
  // No such row: nothing to open.
  expect(openTrade(values, 9)).toBeUndefined();
  expect(openTrade({ owl_trades: "missing" }, 0)).toBeUndefined();
});

test("each reason is one sentence in the screen's language", () => {
  // The words #179 decided, but for the cause each begins with.
  const causes = {
    kind: ["앱이 모르는 구분이라", "The app doesn't know this type"],
    noKind: ["구분이 비어 있어", "The type is empty"],
    shared: ["다른 거래와 ID가 같아", "Another trade has the same ID"],
    formula: ["ID 칸에 수식이 있어", "The ID cell holds a formula"],
    noId: ["아직 ID가 없어", "This trade has no ID yet"],
  } as const;
  for (const why of ["kind", "noKind", "shared", "formula", "noId"] as const) {
    const [ko, en] = causes[why];
    expect(cannotEdit({ why }, "ko")).toBe(`${ko} 여기서 고칠 수 없습니다.`);
    expect(cannotEdit({ why }, "en")).toBe(
      `${en}, so it can't be edited here.`,
    );
  }
  const unused = { why: "unused", cells: ["quantity", "to"] } as const;
  expect(cannotEdit(unused, "ko")).toBe(
    "이 구분이 쓰지 않는 칸(수량, 받는 계좌)에 값이 있어 여기서 고칠 수 없습니다.",
  );
  expect(cannotEdit(unused, "en")).toBe(
    "A cell this type doesn't use (Quantity, To account) has a value, so it can't be edited here.",
  );
});
