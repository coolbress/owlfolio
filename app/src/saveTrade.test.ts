import { expect, test } from "vitest";
import { saveTrade } from "./saveTrade";
import type { Read, Value } from "./sheets";
import type { Saved } from "./write";

const ROW: Value[] = [46000, null, "Main", null, "Buy", "AAPL", "USD", 2.5];

// A writer whose save answers as given, and remembers what it was asked.
function writerOf(...answers: Saved[]) {
  const asked: { row: readonly Value[]; earlier?: string | undefined }[] = [];
  return {
    asked,
    save: async (row: readonly Value[], earlier?: string) => {
      asked.push({ row, earlier });
      const answer = answers.shift();
      if (!answer) throw new Error("no answer left");
      return answer;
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
  const writer = writerOf(
    { state: "failed", id: "tLOST0001" },
    { state: "found", id: "tLOST0001", index: 1 },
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

test("a trade the sheet had no row for is not placed, and nothing is read", async () => {
  const sheet = sheetOf(checks([]));
  const done = await saveTrade(writerOf({ state: "full" }), sheet, ROW);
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

test("without the code's name every message shows one way", async () => {
  const sheet = sheetOf(checks(["first", "second"]));
  const first = await saveTrade(writerOf(saved(0)), sheet, ROW);
  const second = await saveTrade(writerOf(saved(1)), sheet, ROW);
  expect([first, second]).toMatchObject([
    { said: { text: "first", level: "plain" } },
    { said: { text: "second", level: "plain" } },
  ]);
});
