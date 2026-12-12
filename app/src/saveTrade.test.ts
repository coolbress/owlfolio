import { expect, test } from "vitest";
import { saveTrade } from "./saveTrade";
import type { Read, Value } from "./sheets";
import type { Edited, Found, Saved } from "./write";

const ROW: Value[] = [46000, null, "Main", null, "Buy", "AAPL", "USD", 2.5];

// A writer whose save answers as given, and remembers what it was asked. Its
// find and edit are a retry's (#177's Decision of 2026-12-10): unless given,
// a call to them fails the test.
function writerOf(...answers: Saved[]): ReturnType<typeof writerWith> {
  return writerWith(answers);
}

function writerWith(
  answers: Saved[],
  found: Found = { state: "failed" },
  edited: Edited = { state: "failed" },
) {
  const asked: { row: readonly Value[]; earlier?: string | undefined }[] = [];
  const edits: unknown[][] = [];
  return {
    asked,
    edits,
    save: async (row: readonly Value[], earlier?: string) => {
      asked.push({ row, earlier });
      const answer = answers.shift();
      if (!answer) throw new Error("no answer left");
      return answer;
    },
    find: async (_id: string) => found,
    edit: async (
      id: string,
      shown: readonly Value[],
      next: readonly Value[],
    ) => {
      edits.push([id, shown, next]);
      return edited;
    },
  };
}

// A sheet whose check names hold these columns, one cell per trade row.
function sheetOf(read: Read) {
  const names: (readonly string[])[] = [];
  return {
    names,
    read: async (asked: readonly string[]) => {
      names.push(asked);
      return read;
    },
  };
}

const checks = (messages: Value[], levels?: Value[]): Read => ({
  state: "read",
  values: {
    owl_trade_checks: messages.map((m) => [m]),
    owl_trade_check_levels: levels ? levels.map((l) => [l]) : "missing",
  },
});

const saved = (index: number): Saved => ({
  state: "saved",
  id: "tAAAAAAA1",
  index,
  retries: 0,
});

test("the sheet's sentence at the new row comes back as written, a problem for code 1", async () => {
  const sentence = "보유보다 많은 외화를 출금합니다";
  const writer = writerOf(saved(2));
  const sheet = sheetOf(checks([null, "other row", sentence], [null, 2, 1]));
  const done = await saveTrade(writer, sheet, ROW);
  expect(writer.asked).toEqual([{ row: ROW, earlier: undefined }]);
  expect(sheet.names).toEqual([["owl_trade_checks", "owl_trade_check_levels"]]);
  expect(done).toEqual({
    state: "saved",
    id: "tAAAAAAA1",
    said: { text: sentence, level: "problem" },
  });
});

test("swapping the codes swaps the styles and leaves the words", async () => {
  const levelsAt = async (levels: Value[]) => {
    const sheet = sheetOf(checks(["first", "second"], levels));
    const first = await saveTrade(writerOf(saved(0)), sheet, ROW);
    const second = await saveTrade(writerOf(saved(1)), sheet, ROW);
    return [first, second].map((done) => done.state === "saved" && done.said);
  };
  expect(await levelsAt([1, 2])).toEqual([
    { text: "first", level: "problem" },
    { text: "second", level: "note" },
  ]);
  expect(await levelsAt([2, 1])).toEqual([
    { text: "first", level: "note" },
    { text: "second", level: "problem" },
  ]);
});

test("a sheet without the check's name saves and says nothing more", async () => {
  const sheet = sheetOf({ state: "read", values: {} });
  const missing = sheetOf({
    state: "read",
    values: { owl_trade_checks: "missing", owl_trade_check_levels: "missing" },
  });
  for (const one of [sheet, missing]) {
    expect(await saveTrade(writerOf(saved(0)), one, ROW)).toEqual({
      state: "saved",
      id: "tAAAAAAA1",
    });
  }
});

test("a lost answer keeps its ID, and the retry looks for it", async () => {
  // The sheet holds the first write as sent, ID and Order its own.
  const writer = writerWith(
    [
      { state: "failed", id: "tLOST0001" },
      { state: "found", id: "tLOST0001", index: 1 },
    ],
    holding(ROW.map((cell, c) => (c === 3 ? "tLOST0001" : cell))),
  );
  const sheet = sheetOf(checks([null, "a note"], [null, 2]));
  const first = await saveTrade(writer, sheet, ROW);
  expect(first).toEqual({ state: "again", why: "failed", id: "tLOST0001" });
  const retry = await saveTrade(writer, sheet, ROW, "tLOST0001");
  expect(writer.asked[1]?.earlier).toBe("tLOST0001");
  expect(retry).toEqual({
    state: "saved",
    id: "tLOST0001",
    said: { text: "a note", level: "note" },
  });
});

test("a trade the block could not grow a row for is not placed, and nothing is read", async () => {
  const sheet = sheetOf(checks([]));
  const done = await saveTrade(
    writerOf({ state: "notGrown", name: "owl_trades" }),
    sheet,
    ROW,
  );
  expect(done).toEqual({ state: "notPlaced" });
  expect(sheet.names).toEqual([]);
});

test("a sheet of another version is said as such", async () => {
  const other: Saved = { state: "other", sheet: 1, app: 2 };
  const done = await saveTrade(writerOf(other), sheetOf(checks([])), ROW);
  expect(done).toEqual(other);
});

test("a saved trade whose check could not be read says so", async () => {
  const done = await saveTrade(
    writerOf(saved(0)),
    sheetOf({ state: "busy" }),
    ROW,
  );
  expect(done).toEqual({ state: "saved", id: "tAAAAAAA1", unchecked: true });
});

// A retry whose ID the sheet already holds on row 1 (#177's Decision of
// 2026-12-10): the first write landed unseen.
const FIRST: Value[] = [
  46000,
  null,
  "Main",
  "tLOST0001",
  "Buy",
  "AAPL",
  "USD",
  2,
];
const EDITED: Value[] = [46000, null, "Main", null, "Buy", "AAPL", "USD", 2.5];
const found: Saved = { state: "found", id: "tLOST0001", index: 1 };
const holding = (cells: Value[]): Found => ({
  state: "found",
  rows: [{ index: 1, cells }],
});
const note = sheetOf(checks([null, "a note"], [null, 2]));

test("a retry that finds its first write as the form is saved, nothing written", async () => {
  const writer = writerWith([found], holding(FIRST));
  const sent = FIRST.map((cell, c) => (c === 3 ? null : cell));
  const done = await saveTrade(writer, note, sent, "tLOST0001");
  expect(writer.edits).toEqual([]);
  expect(done).toEqual({
    state: "saved",
    id: "tLOST0001",
    said: { text: "a note", level: "note" },
  });
});

test("a retry after an edit changes the first write to the form's values", async () => {
  const writer = writerWith([found], holding(FIRST), {
    state: "edited",
    index: 1,
    row: [],
    differs: [],
  });
  const done = await saveTrade(writer, note, EDITED, "tLOST0001");
  expect(writer.edits).toEqual([["tLOST0001", FIRST, EDITED]]);
  expect(done).toEqual({
    state: "saved",
    id: "tLOST0001",
    said: { text: "a note", level: "note" },
  });
});

test("a change refused, or failed before it was sent, says the first values are the ones saved", async () => {
  const answers: Edited[] = [
    { state: "changed", rows: [] },
    { state: "shared", indexes: [1, 4] },
    { state: "outside", indexes: [1200] },
    { state: "failed" },
    { state: "signedOut" },
  ];
  for (const edited of answers) {
    const writer = writerWith([found], holding(FIRST), edited);
    const done = await saveTrade(writer, note, EDITED, "tLOST0001");
    expect(done).toEqual({ state: "kept", id: "tLOST0001" });
    expect(writer.edits).toHaveLength(1);
  }
});

test("a change that may have landed says neither saved nor first values, and the retry compares again", async () => {
  const answers: Edited[] = [
    { state: "failed", written: true },
    { state: "edited", index: 1, row: [], differs: ["H"] },
  ];
  for (const edited of answers) {
    const writer = writerWith([found], holding(FIRST), edited);
    const done = await saveTrade(writer, note, EDITED, "tLOST0001");
    expect(done).toEqual({ state: "again", why: "failed", id: "tLOST0001" });
  }
  const other: Edited = { state: "other", sheet: 1, app: 2 };
  const writer = writerWith([found], holding(FIRST), other);
  expect(await saveTrade(writer, note, EDITED, "tLOST0001")).toEqual(other);
});

test("the found row's ID case and hidden Order are not the form's to compare", async () => {
  const typedBy = [...FIRST];
  typedBy[1] = 3;
  typedBy[3] = "tlost0001";
  const writer = writerWith([found], holding(typedBy));
  const sent = FIRST.map((cell, c) => (c === 3 ? null : cell));
  const done = await saveTrade(writer, note, sent, "tLOST0001");
  expect(done).toMatchObject({ state: "saved", id: "tLOST0001" });
  expect(writer.edits).toEqual([]);
});

test("a first write gone before it is compared is saved again on the next retry", async () => {
  for (const [lookup, edited] of [
    [{ state: "found", rows: [] }, undefined],
    [{ state: "busy" }, undefined],
    [holding(FIRST), { state: "gone" }],
  ] as [Found, Edited | undefined][]) {
    const writer = writerWith([found], lookup, edited);
    const done = await saveTrade(writer, note, EDITED, "tLOST0001");
    expect(done).toMatchObject({ state: "again", id: "tLOST0001" });
  }
});

test("without the code's name every message shows one way", async () => {
  const sheet = sheetOf(checks(["first", "second"]));
  const first = await saveTrade(writerOf(saved(0)), sheet, ROW);
  const second = await saveTrade(writerOf(saved(1)), sheet, ROW);
  expect([first, second]).toMatchObject([
    { said: { text: "first", level: "plain" } },
    { said: { text: "second", level: "plain" } },
  ]);
});
