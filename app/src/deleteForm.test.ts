import { expect, test } from "vitest";
import {
  answeredDelete,
  askDelete,
  cancelDelete,
  holdsDelete,
  mayDelete,
  pressDelete,
} from "./deleteForm";
import type { DeleteDone } from "./deleteTrade";
import {
  answeredEdit,
  type Editing,
  fromKept,
  isUnsaved,
  keptEdit,
  pressEdit,
  startEdit,
} from "./editForm";
import { openRow } from "./editTrade";
import { typed } from "./saveForm";
import type { Value } from "./sheets";
import { offeredKinds } from "./trade";
import { edit } from "./tradeForm";

const ID = "tAAAAAAA1";
const ROW: Value[] = [
  ...[46037, 3, "ISA", ID, "매수", "005930"],
  ...["KRW", 2, 1000, 10, null, "memo"],
];
const KINDS = offeredKinds(["매수"]);
const opened = startEdit(openRow(ROW));
const changing = typed(opened, (form) => edit(form, "amount", "3000"));
const asked = askDelete(changing);

test("nothing is sent before the question is answered; cancel leaves the form as it was", () => {
  expect(pressDelete(changing).remove).toBeUndefined();
  expect(asked.deleting).toEqual({ asking: true });
  expect(cancelDelete(asked)).toEqual(changing);
});

test("yes sends the row as it opened, once, and the form waits", () => {
  const { remove, ...pressed } = pressDelete(asked);
  // The sheet's values, not the amount typed and not saved.
  expect(remove).toEqual({ id: ID, shown: ROW });
  expect(pressed.saving).toEqual({ busy: true });
  expect(pressDelete(pressed).remove).toBeUndefined();
  expect(typed(pressed, (form) => edit(form, "amount", "9"))).toBe(pressed);
  expect(pressEdit(pressed, KINDS).send).toBeUndefined();
  expect(mayDelete(pressed)).toBe(false);
});

test("a read-only trade, whatever the reason, is never asked about", () => {
  const rows = [
    openRow(ROW.with(4, "이체")),
    openRow(ROW.with(4, null)),
    openRow(ROW.with(3, null)),
    openRow(ROW.with(10, "IRP")),
    openRow(ROW, "shared"),
    openRow(ROW, "formula"),
  ];
  for (const row of rows) {
    const now = startEdit(row);
    expect(mayDelete(now)).toBe(false);
    expect(askDelete(now)).toBe(now);
  }
  expect(mayDelete(opened)).toBe(true);
});

const answer = (done: DeleteDone) => {
  const { remove: _, ...pressed } = pressDelete(asked);
  return answeredDelete(pressed, done);
};

test("a deleted trade leaves nothing unsaved to ask about", () => {
  const after = answer({ state: "deleted" });
  expect(after.deleting).toEqual({ done: { state: "deleted" } });
  expect(isUnsaved(after)).toBe(false);
  expect(mayDelete(after)).toBe(false);
});

test("a row changed in the sheet fills the form, the person's changes kept aside", () => {
  const now = openRow(ROW.with(7, 5));
  const done = { state: "changed", now } as const;
  const after = answer(done);
  expect(after).toMatchObject({
    opened: now,
    form: { draft: { quantity: "5", amount: "1000" } },
    yours: { amount: "3000" },
    deleting: { done },
  });
  // It is the delete that was refused: no save is spoken of.
  expect(after.saving).toEqual({ busy: false });
  // A save of theirs had landed unseen: what the sheet holds is not kept aside.
  const landed = answer({ state: "changed", now: openRow(ROW.with(8, 3000)) });
  expect(landed).not.toHaveProperty("yours");
});

test("a refusal or trouble keeps every field; a retry says the first may have landed", () => {
  const formula: DeleteDone = { state: "formula", columns: [8] };
  expect(answer(formula)).toEqual({
    ...changing,
    deleting: { done: formula },
  });
  const trouble = { state: "again", why: "failed", sent: true } as const;
  const after = answer(trouble);
  expect(after.form).toEqual(changing.form);
  expect(after.deleting).toEqual({ done: trouble });
  const sent = { id: ID, shown: ROW, sent: true };
  const retry = (now: Editing) => pressDelete(askDelete(now)).remove;
  expect(retry(cancelDelete(askDelete(after)))).toEqual(sent);
  // Still known after a save that was stopped, or failed, and a sign-in.
  const empty = typed(after, (form) => edit(form, "amount", ""));
  expect(retry(pressEdit(empty, KINDS))).toEqual(sent);
  const { send: _, ...saving } = pressEdit(after, KINDS);
  const failed = answeredEdit(saving, { state: "again", why: "failed" });
  expect(retry(failed)).toEqual(sent);
  const { draft, edit: kept } = keptEdit(after);
  expect(kept && retry(fromKept(draft, kept))).toEqual(sent);
  // The row seen in the sheet since: that delete did not land.
  const saved = answeredEdit(saving, { state: "saved", id: ID, cells: ROW });
  expect(retry(saved)).toEqual({ id: ID, shown: ROW });
  // Another write still running: the question stays, its "Delete" to press
  // again, and what an earlier try may have done is still known.
  const quiet = answer({ state: "again", why: "saving" });
  expect(quiet).toEqual(askDelete(changing));
  expect(pressDelete(quiet).remove).toEqual({ id: ID, shown: ROW });
  const { remove: __, ...again } = pressDelete(askDelete(after));
  const held = { state: "again", why: "saving", sent: true } as const;
  expect(pressDelete(answeredDelete(again, held)).remove).toEqual(sent);
});

test("a form is kept over a sign-in for a delete that waits for one, or may have landed", () => {
  const opened = startEdit(openRow(ROW));
  const { remove: _, ...running } = pressDelete(askDelete(opened));
  const after = (done: DeleteDone) => answeredDelete(running, done);
  expect(holdsDelete(opened)).toBe(false);
  expect(holdsDelete(after({ state: "again", why: "failed" }))).toBe(false);
  expect(holdsDelete(after({ state: "again", why: "signedOut" }))).toBe(true);
  const sent = after({ state: "again", why: "failed", sent: true });
  expect(holdsDelete(sent)).toBe(true);
  // Leaving it still asks nothing: no input would be lost.
  expect(isUnsaved(sent)).toBe(false);
});

test("a save pressed after a refused delete takes its sentence away", () => {
  const after = answer({ state: "formula", columns: [8] });
  expect(pressEdit(after, KINDS)).not.toHaveProperty("deleting");
});
