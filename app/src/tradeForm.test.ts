import { expect, test } from "vitest";
import { dayFromDate } from "./format";
import { canSave, KINDS, offeredKinds, tradeRow } from "./trade";
import {
  choose,
  dayFromText,
  edit,
  type FormState,
  followZone,
  leave,
  reverse,
  sameForm,
  setDate,
  startForm,
  textFromDay,
} from "./tradeForm";

const day = dayFromDate({ year: 2026, month: 12, day: 10 });
const kinds = offeredKinds(["Deposit", "Buy", "Split", "Buy currency"]);

// The steps a person takes, in order.
const through = (state: FormState, ...steps: ((s: FormState) => FormState)[]) =>
  steps.reduce((now, step) => step(now), state);

test("a message is not said while typing, only once the field is left", () => {
  const typed = through(
    startForm(day),
    (s) => choose(s, "buy"),
    (s) => edit(s, "amount", "abc"),
  );
  expect(typed.notes).toEqual({});
  expect(leave(typed, "amount").notes.amount?.problem).toBe("notNumber");
});

test("an empty required field is told on leaving, and the message goes once it is fixed", () => {
  const start = choose(startForm(day), "deposit");
  const left = leave(start, "amount");
  expect(left.notes.amount?.problem).toBe("empty");
  const fixed = edit(left, "amount", "5");
  expect(fixed.notes.amount?.problem).toBeUndefined();
  // Another field is not judged by an edit of this one.
  expect(Object.keys(fixed.notes)).toEqual(["amount"]);
});

test("typing in a field that was told wrong says nothing new, and its message goes once it is right", () => {
  const left = leave(choose(startForm(day), "deposit"), "amount");
  const typing = edit(left, "amount", "abc");
  expect(typing.notes.amount?.problem).toBe("empty");
  expect(edit(typing, "amount", "5").notes.amount?.problem).toBeUndefined();
  // Told right on leaving, then typed wrong: nothing until it is left again.
  const right = leave(edit(left, "amount", "5"), "amount");
  expect(edit(right, "amount", "5x").notes.amount?.problem).toBeUndefined();
  expect(
    leave(edit(right, "amount", "5x"), "amount").notes.amount?.problem,
  ).toBe("notNumber");
});

test("an optional field left empty says nothing", () => {
  const left = leave(choose(startForm(day), "deposit"), "currency");
  expect(left.notes.currency?.problem).toBeUndefined();
  expect(leave(left, "date").notes.date?.problem).toBeUndefined();
  expect(leave(startForm(), "date").notes.date?.problem).toBe("empty");
  expect(leave(startForm(day), "kind").notes.kind?.problem).toBe("empty");
});

test.each([
  ["1,500", "1500"],
  ["1.500", "1.5"],
  ["2,5", "2.5"],
  ["1,300,000.50", "1300000.5"],
  ["1.300.000,50", "1300000.5"],
  // The same as typed: nothing is shown.
  ["2.5", undefined],
  ["1500", undefined],
])("leaving a quantity of %s tells it was read as %s", (typed, plain) => {
  const state = through(
    startForm(day),
    (s) => choose(s, "buy"),
    (s) => edit(s, "quantity", typed),
    (s) => leave(s, "quantity"),
  );
  expect(state.notes.quantity?.readAs).toBe(plain);
  expect(state.notes.quantity?.problem).toBeUndefined();
  // Editing the field again drops what was said of the text before.
  expect(edit(state, "quantity", `${typed}0`).notes.quantity?.readAs).toBe(
    undefined,
  );
});

test("a reverse split takes the shares typed away, with no minus key needed (#176)", () => {
  const split = through(
    startForm(day),
    (s) => choose(s, "split"),
    (s) => edit(s, "code", "AAA"),
    (s) => edit(s, "quantity", "5"),
  );
  const quantity = (state: FormState) => tradeRow(state.draft, kinds)[7];
  expect(quantity(split)).toBe(5);
  const reversed = reverse(split, true);
  expect(quantity(reversed)).toBe(-5);
  // A minus typed on a keyboard that has one says the same.
  expect(quantity(edit(reversed, "quantity", "-5"))).toBe(-5);
  expect(quantity(reverse(reversed, false))).toBe(5);
  // Only a split's quantity: a buy's draft with the choice on keeps its sign
  // (choosing another type also turns the choice off).
  const buy = { ...reversed.draft, kind: "buy" as const, amount: "100" };
  expect(tradeRow(buy, kinds)[7]).toBe(5);
  // No shares taken away is 0, not -0.
  expect(Object.is(quantity(edit(reversed, "quantity", "0")), 0)).toBe(true);
});

test("a reverse split's quantity is said, on leaving, with the sign the row takes", () => {
  const typed = through(
    startForm(day),
    (s) => choose(s, "split"),
    (s) => reverse(s, true),
    (s) => edit(s, "quantity", "1,500"),
    (s) => leave(s, "quantity"),
  );
  expect(typed.notes.quantity?.readAs).toBe("-1500");
  const plain = through(
    typed,
    (s) => edit(s, "quantity", "5"),
    (s) => leave(s, "quantity"),
  );
  expect(plain.notes.quantity?.readAs).toBe("-5");
  // Back to a split that adds: as typed, nothing to say.
  expect(
    leave(reverse(plain, false), "quantity").notes.quantity?.readAs,
  ).toBeUndefined();
});

test("a minus is read in a split's quantity only", () => {
  const split = through(
    startForm(day),
    (s) => choose(s, "split"),
    (s) => edit(s, "quantity", "-1,5"),
    (s) => leave(s, "quantity"),
  );
  expect(split.notes.quantity).toEqual({ problem: undefined, readAs: "-1.5" });
  // The same text typed in a buy's quantity is no number: said on leaving.
  const buy = edit(choose(split, "buy"), "quantity", "-1,5");
  expect(buy.notes.quantity?.problem).toBeUndefined();
  expect(leave(buy, "quantity").notes.quantity?.problem).toBe("notNumber");
});

test("nothing works out the amount from quantity and price", () => {
  const state = through(
    startForm(day),
    (s) => choose(s, "buy"),
    (s) => edit(s, "code", "AAPL"),
    (s) => edit(s, "quantity", "10"),
    (s) => leave(s, "quantity"),
    (s) => edit(s, "fee", "2"),
    (s) => leave(s, "fee"),
  );
  expect(state.draft.amount).toBe("");
  expect(canSave(state.draft, kinds)).toEqual({ ok: false, stops: ["amount"] });
  expect(() => tradeRow(state.draft, kinds)).toThrow();
});

// Decided 2026-12-10 (#176): unless the two types show the same fields under
// the same labels, a change of type empties every field of the type, with its
// notes; nothing is kept hidden for a return. This replaced "keeps what is
// shared", under which a field no longer shown kept its text for the return.
test("changing the type keeps date, account and note, and brings nothing back on return", () => {
  const buy = through(
    startForm(day),
    (s) => choose(s, "buy"),
    (s) => edit(s, "account", "Brokerage"),
    (s) => edit(s, "note", "first"),
    (s) => edit(s, "quantity", "10"),
    (s) => edit(s, "amount", "abc"),
    (s) => leave(s, "amount"),
  );
  const split = choose(buy, "split");
  expect(split.draft).toMatchObject({
    date: day,
    account: "Brokerage",
    note: "first",
    amount: "",
  });
  // The amount is gone with its message.
  expect(split.notes.amount).toBeUndefined();
  const row = tradeRow({ ...split.draft, code: "AAPL", quantity: "1" }, kinds);
  expect(row[2]).toBe("Brokerage");
  expect(row[8]).toBeNull();
  // Back to the buy: the amount is not brought back.
  expect(choose(split, "buy").draft.amount).toBe("");
});

test("a split's 5 does not become a buy's quantity, and the reverse choice goes back to Split", () => {
  const split = through(
    startForm(day),
    (s) => choose(s, "split"),
    (s) => edit(s, "code", "AAA"),
    (s) => edit(s, "quantity", "5"),
    (s) => reverse(s, true),
    (s) => leave(s, "quantity"),
  );
  expect(split.notes.quantity?.readAs).toBe("-5");
  const buy = choose(split, "buy");
  expect(buy.draft.quantity).toBe("");
  expect(buy.notes.quantity).toBeUndefined();
  expect(buy.draft.reverse).toBe(false);
  // The two forms differ, so every field of the type goes, the code too.
  expect(buy.draft.code).toBe("");
  expect(choose(buy, "split").draft.reverse).toBe(false);
});

test("only Buy and Sell, and Deposit and Withdrawal, show one form", () => {
  const pairs = KINDS.flatMap((a, i) =>
    KINDS.slice(i + 1).flatMap((b) => (sameForm(a, b) ? [`${a}-${b}`] : [])),
  );
  expect(pairs).toEqual(["deposit-withdrawal", "buy-sell"]);
});

test("a buy's amount does not become a deposit's", () => {
  const buy = through(
    startForm(day),
    (s) => choose(s, "buy"),
    (s) => edit(s, "currency", "USD"),
    (s) => edit(s, "amount", "1,500"),
    (s) => leave(s, "amount"),
  );
  const deposit = choose(buy, "deposit");
  expect(deposit.draft).toMatchObject({ amount: "", currency: "" });
  expect(deposit.notes.amount).toBeUndefined();
});

test("deposit, then buy, then deposit again: the deposit's amount is not brought back", () => {
  const deposit = through(
    startForm(day),
    (s) => choose(s, "deposit"),
    (s) => edit(s, "amount", "700"),
  );
  const back = through(
    deposit,
    (s) => choose(s, "buy"),
    (s) => choose(s, "deposit"),
  );
  expect(back.draft.amount).toBe("");
  // A withdrawal shows the same fields under the same labels: kept.
  expect(choose(deposit, "withdrawal").draft.amount).toBe("700");
});

test("a buy's 3 carries on as a sell's 3, with code, amount and fee", () => {
  const buy = through(
    startForm(day),
    (s) => choose(s, "buy"),
    (s) => edit(s, "code", "AAA"),
    (s) => edit(s, "quantity", "3"),
    (s) => edit(s, "amount", "1,500"),
    (s) => edit(s, "fee", "2"),
    (s) => leave(s, "amount"),
  );
  const sell = choose(buy, "sell");
  expect(sell.draft).toMatchObject({
    code: "AAA",
    quantity: "3",
    amount: "1,500",
    fee: "2",
  });
  expect(sell.notes.amount?.readAs).toBe("1500");
});

test("a buy's code does not become the currency bought", () => {
  const buy = through(
    startForm(day),
    (s) => choose(s, "buy"),
    (s) => edit(s, "code", "AAPL"),
    (s) => edit(s, "currency", "USD"),
    (s) => leave(s, "code"),
  );
  const fx = choose(buy, "fx_buy");
  expect(fx.draft.code).toBe("");
  expect(fx.notes.code).toBeUndefined();
  // "Currency" became "Currency paid": emptied too.
  expect(fx.draft.currency).toBe("");
});

test("a change of type clears a message that no longer holds, and raises or revives none", () => {
  const deposit = leave(choose(startForm(day), "deposit"), "amount");
  expect(deposit.notes.amount?.problem).toBe("empty");
  const split = choose(deposit, "split");
  expect(split.notes.amount?.problem).toBeUndefined();
  // Back to a type that needs it: not told again until it is left again.
  expect(choose(split, "deposit").notes.amount?.problem).toBeUndefined();
});

test("a tapped value is an edit: the row holds it, the currency in capitals", () => {
  const state = through(
    startForm(day),
    (s) => choose(s, "fx_buy"),
    (s) => edit(s, "account", "Pension"),
    (s) => edit(s, "code", "usd"),
    (s) => edit(s, "currency", "krw"),
    (s) => edit(s, "quantity", "1,000"),
    (s) => edit(s, "amount", "1,300,000"),
  );
  const kinds = offeredKinds(["Buy currency"]);
  expect(tradeRow(state.draft, kinds)).toEqual([
    day,
    null,
    "Pension",
    null,
    "Buy currency",
    "USD",
    "KRW",
    1000,
    1300000,
    null,
    null,
    null,
  ]);
});

test("the date is a calendar day, and any past day is taken", () => {
  expect(textFromDay(day)).toBe("2026-12-10");
  expect(dayFromText("2026-12-10")).toBe(day);
  const old = dayFromDate({ year: 1999, month: 1, day: 2 });
  expect(dayFromText(textFromDay(old))).toBe(old);
  for (const text of [
    "",
    "2026-02-31",
    "2026-13-01",
    "10/12/2026",
    "2026-1-1",
  ]) {
    expect(dayFromText(text), text).toBeUndefined();
  }
  expect(textFromDay(undefined)).toBe("");
  expect(textFromDay(Number.NaN)).toBe("");
  const chosen = setDate(startForm(), dayFromText("2026-12-10"));
  expect(chosen.draft.date).toBe(day);
  expect(setDate(chosen, dayFromText("")).draft.date).toBeUndefined();
});

// 12:00 UTC on 2026-12-10 is already the 11th in Kiritimati (+14) and still the
// 10th in Pago Pago (-11): two sheets, two todays.
const noon = new Date("2026-12-10T12:00:00Z");

test("an untouched date moves to the sheet's today, in any zone", () => {
  const start = startForm(day);
  expect(followZone(start, "Pacific/Kiritimati", noon).draft.date).toBe(
    day + 1,
  );
  expect(followZone(start, "Pacific/Pago_Pago", noon).draft.date).toBe(day);
});

test("a date the person set stays, even a cleared one", () => {
  const set = setDate(startForm(day), day - 3);
  expect(followZone(set, "Pacific/Kiritimati", noon).draft.date).toBe(day - 3);
  const cleared = setDate(startForm(day), undefined);
  expect(followZone(cleared, "Pacific/Kiritimati", noon).draft.date).toBe(
    undefined,
  );
});

test("moving the date keeps what else was typed and told", () => {
  const typed = through(
    choose(startForm(day), "deposit"),
    (s) => edit(s, "amount", "abc"),
    (s) => leave(s, "amount"),
  );
  const moved = followZone(typed, "Pacific/Kiritimati", noon);
  expect(moved.draft.amount).toBe("abc");
  expect(moved.notes.amount?.problem).toBe("notNumber");
  expect(moved.dateTouched).toBe(false);
});
