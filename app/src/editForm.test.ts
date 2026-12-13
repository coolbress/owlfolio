import { expect, test } from "vitest";
import {
  answeredEdit,
  isEdited,
  isUnsaved,
  maySave,
  pressEdit,
  startEdit,
} from "./editForm";
import { openRow } from "./editTrade";
import { typed } from "./saveForm";
import type { Value } from "./sheets";
import { offeredKinds } from "./trade";
import { choose, edit } from "./tradeForm";

const ID = "tAAAAAAA1";
const ROW: Value[] = [
  ...[46037, 3, "ISA", ID, "매수", "005930"],
  ...["KRW", 2, 1000, 10, null, "memo"],
];
const KINDS = offeredKinds(["매수", "매도", "배당", "분할"]);

const opened = startEdit(openRow(ROW));
const amount = (text: string, from = opened) =>
  typed(from, (form) => edit(form, "amount", text));

test("an edit is sent only once something is changed, and once at a time", () => {
  expect(isEdited(opened)).toBe(false);
  expect(pressEdit(opened, KINDS).send).toBeUndefined();
  // Typed back to what it was: nothing is changed.
  expect(isEdited(amount("1000", amount("3000")))).toBe(false);
  const pressed = pressEdit(amount("3000"), KINDS);
  expect(pressed.send).toEqual({
    id: ID,
    shown: ROW,
    next: ROW.with(8, 3000),
    tried: [],
  });
  expect(pressed.saving.busy).toBe(true);
  // The state it was pressed on still holds the edit sent: not given again.
  expect(pressEdit(pressed, KINDS).send).toBeUndefined();
  expect(typed(pressed, (form) => edit(form, "amount", "9"))).toBe(pressed);
});

test("a part that stops the save is told under it, and nothing is sent", () => {
  const pressed = pressEdit(amount(""), KINDS);
  expect(pressed.send).toBeUndefined();
  expect(pressed.form.notes.amount?.problem).toBe("empty");
  expect(pressed.saving.busy).toBe(false);
});

test("a row changed in the sheet fills the form, the person's changes kept aside", () => {
  const changing = typed(amount("3000"), (form) => edit(form, "note", "new"));
  const now = openRow(ROW.with(7, 5));
  const after = answeredEdit(pressEdit(changing, KINDS), {
    state: "changed",
    now,
  });
  expect(after.form.draft).toMatchObject({
    quantity: "5",
    amount: "1000",
    note: "memo",
  });
  expect(after.yours).toEqual({ amount: "3000", note: "new" });
  expect(isEdited(after)).toBe(false);
  // Changed again after one was retyped: both are still kept, the last typed.
  const again = pressEdit(amount("3500", after), KINDS);
  expect(again.send?.shown).toEqual(ROW.with(7, 5));
  const twice = answeredEdit(again, { state: "changed", now: openRow(ROW) });
  expect(twice.yours).toEqual({ amount: "3500", note: "new" });
  // Gone once a save lands.
  const saved = answeredEdit(pressEdit(amount("3500", twice), KINDS), {
    state: "saved",
    id: ID,
    cells: ROW.with(8, 3500),
  });
  expect(saved.yours).toBeUndefined();
});

test("a row the sheet made read-only is shown so, with nothing to save", () => {
  const now = openRow(ROW.with(4, "옵션"));
  const after = answeredEdit(pressEdit(amount("3000"), KINDS), {
    state: "changed",
    now,
  });
  expect(after.opened).toEqual(now);
  expect(after.yours).toEqual({ amount: "3000" });
  expect(isEdited(after)).toBe(false);
  expect(pressEdit(after, KINDS).send).toBeUndefined();
});

test("the changes kept leave out what another type dropped, and sign a split's shares", () => {
  const now = openRow(ROW.with(9, 11));
  const dividend = typed(opened, (form) =>
    edit(edit(choose(form, "dividend"), "code", "005930"), "amount", "700"),
  );
  expect(
    answeredEdit(pressEdit(dividend, KINDS), { state: "changed", now }).yours,
  ).toEqual({ kind: "dividend", amount: "700", currency: "", fee: "" });
  const split = startEdit(
    openRow([46037, null, null, ID, "분할", "AAPL", null, 5]),
  );
  const away = typed(split, (form) => ({
    ...form,
    draft: { ...form.draft, reverse: true },
  }));
  expect(
    answeredEdit(pressEdit(away, KINDS), { state: "changed", now }).yours,
  ).toEqual({ quantity: "-5" });
});

test("a saved edit goes on from the row as the sheet has it", () => {
  const cells = ROW.with(8, 3000);
  const after = answeredEdit(pressEdit(amount("3000"), KINDS), {
    state: "saved",
    id: ID,
    cells,
    said: { text: "a note", level: "note" },
  });
  expect(isEdited(after)).toBe(false);
  expect(pressEdit(amount("4000", after), KINDS).send?.shown).toEqual(cells);
});

test("trouble keeps every field, and what may have landed goes with the retry", () => {
  const changing = amount("3000");
  const sent = ROW.with(8, 3000);
  const after = answeredEdit(pressEdit(changing, KINDS), {
    state: "again",
    why: "failed",
    sent,
  });
  expect(after.form).toEqual(changing.form);
  expect(pressEdit(after, KINDS).send?.tried).toEqual([sent]);
  // Typed back to what it opened with, it can still be saved: the sheet may
  // hold the change.
  const back = pressEdit(amount("1000", after), KINDS);
  expect(back.send?.next).toEqual(ROW);
  // Another save still running: the button is freed and nothing is said.
  const busy = answeredEdit(pressEdit(changing, KINDS), {
    state: "again",
    why: "saving",
  });
  expect(busy.saving).toEqual({ busy: false });
});

test("a value typed back after a change that landed unseen is kept aside too", () => {
  const sent = ROW.with(8, 3000);
  const trouble = { state: "again", why: "failed", sent } as const;
  const after = answeredEdit(pressEdit(amount("3000"), KINDS), trouble);
  const back = pressEdit(amount("1000", after), KINDS);
  // The fee followed the amount: the row is neither the one sent nor the old.
  const now = openRow(sent.with(9, 30));
  const changed = answeredEdit(back, { state: "changed", now, first: true });
  expect(changed.yours).toEqual({ amount: "1000" });
  expect(changed.tried).toEqual([]);
  // The sheet holds the old amount after all: there is nothing to keep.
  const held = openRow(ROW.with(9, 30));
  const same = answeredEdit(back, { state: "changed", now: held });
  expect(same).not.toHaveProperty("yours");
});

test("a change, one kept aside and one that may have landed are unsaved", () => {
  expect(isUnsaved(opened)).toBe(false);
  expect(isUnsaved(amount("3000"))).toBe(true);
  expect(isUnsaved({ ...opened, yours: { note: "" } })).toBe(true);
  expect(isUnsaved({ ...opened, tried: [ROW.with(8, 3000)] })).toBe(true);
  expect(isUnsaved(pressEdit(amount("3000"), KINDS))).toBe(false);
});

test("a refusal keeps the form, the changes kept aside and what may have landed", () => {
  const sheets = openRow(ROW.with(7, 5));
  const first = answeredEdit(pressEdit(amount("3000"), KINDS), {
    state: "changed",
    now: sheets,
  });
  const changing = amount("3500", first);
  const sent = ROW.with(7, 5).with(8, 3500);
  const moved = { state: "moved", row: 12, written: true, sent } as const;
  const after = answeredEdit(pressEdit(changing, KINDS), moved);
  expect(after).toEqual({
    opened: sheets,
    form: changing.form,
    saving: { busy: false, done: moved },
    tried: [sent],
    yours: { amount: "3000" },
  });
  // The sheet may hold the amount: typed back, it can still be saved.
  expect(maySave(amount("1000", after))).toBe(true);
  const gone = answeredEdit(pressEdit(after, KINDS), { state: "gone" });
  expect(gone).toEqual({
    ...after,
    saving: { busy: false, done: { state: "gone" } },
  });
});
