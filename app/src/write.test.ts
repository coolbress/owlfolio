import { readFileSync } from "node:fs";
import { afterEach, expect, test } from "vitest";
import { dayFromDate } from "./format";
import type { Value } from "./sheets";
import { newId, rowAddress, sent, takenIds, topBlank } from "./write";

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

test("the module has no append, insert or back-off of its own", () => {
  const text = readFileSync(new URL("./write.ts", import.meta.url), "utf8");
  for (const word of [
    "append",
    "OVERWRITE",
    "INSERT_ROWS",
    "appendDimension",
    "insertDimension",
    "429",
    "sleep",
    "setTimeout",
  ]) {
    expect(text).not.toContain(word);
  }
});
