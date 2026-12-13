import { expect, test } from "vitest";
import { deleteTrade } from "./deleteTrade";
import type { Value } from "./sheets";
import type { Edited } from "./write";

const ID = "tAAAAAAA1";
const SHOWN: Value[] = [
  ...[46037, 3, "ISA", ID, "매수", "005930"],
  ...["KRW", 2, 1000, 10, null, "memo"],
];
const ask = (answer: Edited, sent?: true) =>
  deleteTrade(
    { empty: async () => answer },
    { id: ID, shown: SHOWN, ...(sent && { sent }) },
  );

test("a trade is emptied by its ID and what the app showed of it", async () => {
  const asked: unknown[] = [];
  const blank = Array<Value>(12).fill(null);
  const empty = async (...args: unknown[]): Promise<Edited> => {
    asked.push(args);
    return { state: "edited", index: 0, row: blank, differs: [] };
  };
  expect(await deleteTrade({ empty }, { id: ID, shown: SHOWN })).toEqual({
    state: "deleted",
  });
  expect(asked).toEqual([[ID, SHOWN]]);
});

test("another trade on the emptied row by then, one typed with no ID too, is no failed delete", async () => {
  const typed = SHOWN.with(3, null).with(1, null);
  const differs = ["A", "C", "E", "F", "G", "H", "I", "J", "L"];
  expect(await ask({ state: "edited", index: 0, row: typed, differs })).toEqual(
    { state: "deleted" },
  );
});

test("a retry that finds the trade gone is deleted; a first try says it was gone", async () => {
  expect(await ask({ state: "gone" })).toEqual({ state: "gone" });
  expect(await ask({ state: "gone" }, true)).toEqual({ state: "deleted" });
});

test("a row changed in the sheet is given as it is now", async () => {
  const now = SHOWN.with(7, 5);
  const rows = [{ index: 0, cells: now }];
  expect(await ask({ state: "changed", rows })).toMatchObject({
    state: "changed",
    now: { id: ID, cells: now, draft: { quantity: "5" } },
  });
  expect(
    await ask({ state: "changed", rows: [...rows, { index: 3, cells: now }] }),
  ).toMatchObject({ now: { blocked: { why: "shared" } } });
});

test("a refusal comes back as the writer gave it", async () => {
  const refusals: Edited[] = [
    { state: "shared", indexes: [0, 2] },
    { state: "outside", indexes: [900] },
    { state: "formula", columns: [8] },
    { state: "other", sheet: 9, app: 8 },
    { state: "moved", row: 12, written: true },
  ];
  for (const refusal of refusals) expect(await ask(refusal)).toEqual(refusal);
});

test("trouble says whether the delete may have landed, after a retry too", async () => {
  const again = { state: "again", why: "failed" };
  expect(await ask({ state: "failed" })).toEqual(again);
  expect(await ask({ state: "failed", written: true })).toEqual({
    ...again,
    sent: true,
  });
  // The first try may have landed: a retry that sent nothing keeps that.
  expect(await ask({ state: "failed" }, true)).toEqual({
    ...again,
    sent: true,
  });
  expect(await ask({ state: "saving" })).toEqual({
    state: "again",
    why: "saving",
  });
});
