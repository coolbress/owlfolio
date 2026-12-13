import { expect, test } from "vitest";
import { saveEdit } from "./saveEdit";
import type { Read, Value } from "./sheets";
import type { Edited } from "./write";

const ID = "tAAAAAAA1";
const SHOWN: Value[] = [
  ...[46037, 3, "ISA", ID, "매수", "005930"],
  ...["KRW", 2, 1000, 10, null, "memo"],
];
// The amount changed, as the form gives the row.
const NEXT = SHOWN.with(8, 3000);
const EDIT = { id: ID, shown: SHOWN, next: NEXT, tried: [] };

// A writer answering in turn, and what each edit was asked.
function writerOf(...answers: Edited[]) {
  const asked: { shown: readonly Value[]; next: readonly Value[] }[] = [];
  return {
    asked,
    edit: async (
      _: string,
      shown: readonly Value[],
      next: readonly Value[],
    ) => {
      asked.push({ shown, next });
      const answer = answers.shift();
      if (!answer) throw new Error("no answer left");
      return answer;
    },
  };
}

const sheetOf = (read: Read) => ({ read: async () => read });
const quiet = sheetOf({ state: "read", values: {} });

const changedTo = (...rows: Value[][]): Edited => ({
  state: "changed",
  rows: rows.map((cells, index) => ({ index, cells })),
});

test("a saved edit comes back with its row and the sheet's check of it", async () => {
  const writer = writerOf({
    state: "edited",
    index: 1,
    row: NEXT,
    differs: [],
  });
  const sheet = sheetOf({
    state: "read",
    values: {
      owl_trade_checks: [["another row's"], ["a problem"]],
      owl_trade_check_levels: [[2], [1]],
    },
  });
  expect(await saveEdit(writer, sheet, EDIT)).toEqual({
    state: "saved",
    id: ID,
    cells: NEXT,
    said: { text: "a problem", level: "problem" },
  });
  expect(writer.asked).toEqual([{ shown: SHOWN, next: NEXT }]);
});

test("a row changed in the sheet is given as it is now, and nothing more is sent", async () => {
  const now = SHOWN.with(7, 5);
  const writer = writerOf(changedTo(now));
  expect(await saveEdit(writer, quiet, EDIT)).toMatchObject({
    state: "changed",
    now: { id: ID, cells: now, draft: { quantity: "5", amount: "1000" } },
  });
  expect(writer.asked).toHaveLength(1);
  // The person's amount, and another cell changed besides: still changed.
  const both = writerOf(changedTo(NEXT.with(11, "theirs")));
  expect((await saveEdit(both, quiet, EDIT)).state).toBe("changed");
  // Two rows hold the ID by now: which one is meant is unknown, though one
  // holds the person's values.
  expect(
    await saveEdit(writerOf(changedTo(NEXT, now)), quiet, EDIT),
  ).toMatchObject({ state: "changed", now: { blocked: { why: "shared" } } });
});

test("a refusal comes back as the writer gave it", async () => {
  const refusals: Edited[] = [
    { state: "gone" },
    { state: "shared", indexes: [0, 2] },
    { state: "outside", indexes: [900] },
    { state: "formula", columns: [8] },
    { state: "moved", row: 12, written: true },
    { state: "other", sheet: 9, app: 8 },
  ];
  for (const refusal of refusals) {
    expect(await saveEdit(writerOf(refusal), quiet, EDIT)).toEqual(refusal);
  }
});

test("trouble says which cells may have landed, if any were sent", async () => {
  const answer = (edited: Edited) => saveEdit(writerOf(edited), quiet, EDIT);
  const again = { state: "again", why: "failed" };
  expect(await answer({ state: "failed" })).toEqual(again);
  expect(await answer({ state: "failed", written: true })).toEqual({
    ...again,
    sent: NEXT,
  });
  // Read back otherwise: what the row holds is not known.
  expect(
    await answer({ state: "edited", index: 0, row: SHOWN, differs: ["I"] }),
  ).toEqual({ ...again, sent: NEXT });
  expect(await answer({ state: "saving" })).toEqual({
    state: "again",
    why: "saving",
  });
});

test("a retry that finds its first write landed is saved, nothing more sent", async () => {
  // The fee is a formula following the amount: it changed with it.
  const landed = NEXT.with(9, 30);
  const writer = writerOf(changedTo(landed));
  expect(
    await saveEdit(writer, quiet, { ...EDIT, tried: [NEXT] }),
  ).toMatchObject({ state: "saved", cells: landed });
  expect(writer.asked).toHaveLength(1);
});

test("a retry refused after its first write landed says the first values are saved", async () => {
  const edit = { ...EDIT, next: SHOWN.with(8, 4000), tried: [NEXT] };
  // A fee that followed the amount, or someone's own change, is not told apart.
  const followed = NEXT.with(9, 30);
  expect(
    await saveEdit(writerOf(changedTo(followed)), quiet, edit),
  ).toMatchObject({ state: "changed", now: { cells: followed }, first: true });
  // The second change meets a formula.
  const formula: Edited = { state: "formula", columns: [8] };
  expect(
    await saveEdit(writerOf(changedTo(NEXT), formula), quiet, edit),
  ).toEqual({ ...formula, first: true });
  // The first write did not land, or sent nothing: nothing of it is there.
  const theirs = SHOWN.with(7, 5);
  for (const tried of [NEXT, SHOWN]) {
    const done = await saveEdit(writerOf(changedTo(theirs)), quiet, {
      ...edit,
      tried: [tried],
    });
    expect(done).not.toHaveProperty("first");
  }
});

test("a retry with other values changes the first write to them", async () => {
  const last = SHOWN.with(8, 4000);
  const writer = writerOf(changedTo(NEXT), {
    state: "edited",
    index: 0,
    row: last,
    differs: [],
  });
  const edit = { ...EDIT, next: last, tried: [NEXT] };
  expect(await saveEdit(writer, quiet, edit)).toMatchObject({
    state: "saved",
    cells: last,
  });
  expect(writer.asked[1]).toEqual({ shown: NEXT, next: last });
  // Typed back to what it opened with: the first write is undone, not "saved".
  const back = writerOf(changedTo(NEXT), {
    state: "edited",
    index: 0,
    row: SHOWN,
    differs: [],
  });
  await saveEdit(back, quiet, { ...edit, next: SHOWN });
  expect(back.asked[1]).toEqual({ shown: NEXT, next: SHOWN });
});
