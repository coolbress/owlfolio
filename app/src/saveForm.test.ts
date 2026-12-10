import { expect, test } from "vitest";
import { dayFromDate } from "./format";
import { answered, idle, press, typed } from "./saveForm";
import { offeredKinds } from "./trade";
import { choose, edit, type FormState, startForm } from "./tradeForm";

const day = dayFromDate({ year: 2026, month: 12, day: 10 });
const kinds = offeredKinds(["Deposit", "Buy", "Split"]);

const deposit = (): FormState =>
  edit(choose(startForm(day), "deposit"), "amount", "2,5");

test("a form that may not be saved tells every stop and sends nothing", () => {
  const form = choose(startForm(day), "buy");
  const pressed = press({ form, saving: idle }, kinds);
  expect(pressed.row).toBeUndefined();
  expect(pressed.saving.busy).toBe(false);
  expect(pressed.form.notes.amount?.problem).toBe("empty");
  expect(pressed.form.notes.code?.problem).toBe("empty");
});

test("a pressed save sends the row once, and a second press while it runs sends nothing", () => {
  const pressed = press({ form: deposit(), saving: idle }, kinds);
  expect(pressed.row?.[0]).toBe(day);
  expect(pressed.row?.[4]).toBe("Deposit");
  expect(pressed.row?.[8]).toBe(2.5);
  expect(pressed.saving.busy).toBe(true);
  expect(press(pressed, kinds).row).toBeUndefined();
});

test("a trouble keeps every field and the ID, and the retry sends that ID", () => {
  const form = deposit();
  const pressed = press({ form, saving: idle }, kinds);
  const after = answered(pressed, {
    state: "again",
    why: "failed",
    id: "tLOST0001",
  });
  expect(after.form).toEqual(form);
  expect(after.saving).toEqual({
    busy: false,
    done: { state: "again", why: "failed", id: "tLOST0001" },
    earlier: "tLOST0001",
  });
  const retry = press(after, kinds);
  expect(retry.saving.earlier).toBe("tLOST0001");
  expect(retry.saving.done).toBeUndefined();
  // A second trouble with no ID keeps the first one's.
  const again = answered(retry, { state: "again", why: "busy" });
  expect(again.saving.earlier).toBe("tLOST0001");
});

test("first values kept keep every field, and the ID for the next retry", () => {
  const form = deposit();
  const pressed = press(
    { form, saving: { busy: false, earlier: "t1" } },
    kinds,
  );
  const after = answered(pressed, { state: "kept", id: "t1" });
  expect(after.form).toEqual(form);
  expect(after.saving.earlier).toBe("t1");
});

test("a trade not placed keeps every field", () => {
  const form = deposit();
  const after = answered(press({ form, saving: idle }, kinds), {
    state: "notPlaced",
  });
  expect(after.form).toEqual(form);
  expect(after.saving).toEqual({ busy: false, done: { state: "notPlaced" } });
});

test("a saved trade with nothing to say empties the form on its date and forgets the ID", () => {
  const pressed = press(
    { form: deposit(), saving: { busy: false, earlier: "tLOST0001" } },
    kinds,
  );
  const done = { state: "saved", id: "tLOST0001" } as const;
  const after = answered(pressed, done);
  expect(after.form).toEqual(startForm(day));
  expect(after.saving).toEqual({ busy: false, done });
});

test("a saved trade the sheet speaks of keeps its values, and the next save changes that row", () => {
  const form = deposit();
  const done = {
    state: "saved",
    id: "t1",
    said: { text: "a note", level: "note" },
  } as const;
  const after = answered(press({ form, saving: idle }, kinds), done);
  expect(after.form).toEqual(form);
  expect(after.saving).toEqual({ busy: false, done, earlier: "t1" });
  // Saved again, the ID goes with it: the row found by it is changed.
  const fixed = press(
    typed(after, (was) => edit(was, "amount", "3")),
    kinds,
  );
  expect(fixed.row?.[8]).toBe(3);
  expect(fixed.saving.earlier).toBe("t1");
});

test("the writer's answer to a second save at once frees the button and says nothing", () => {
  const form = deposit();
  const pressed = press(
    { form, saving: { busy: false, earlier: "t1" } },
    kinds,
  );
  expect(answered(pressed, { state: "again", why: "saving" })).toEqual({
    form,
    saving: { busy: false, earlier: "t1" },
  });
});

test("a date the person set stays theirs after a save", () => {
  const form = { ...deposit(), dateTouched: true };
  const pressed = press({ form, saving: idle }, kinds);
  const after = answered(pressed, { state: "saved", id: "t1" });
  expect(after.form.dateTouched).toBe(true);
  expect(after.form.draft.date).toBe(day);
});

test("the form takes no edit while a save runs, and takes them again after", () => {
  const pressed = press({ form: deposit(), saving: idle }, kinds);
  const amount = (form: FormState) => edit(form, "amount", "9");
  expect(typed(pressed, amount)).toBe(pressed);
  const failed = answered(pressed, { state: "again", why: "failed" });
  expect(typed(failed, amount).form.draft.amount).toBe("9");
});
