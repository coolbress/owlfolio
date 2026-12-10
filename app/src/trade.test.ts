import { expect, test } from "vitest";
import contract from "../contract.json" with { type: "json" };
import { dayFromDate } from "./format";
import {
  canSave,
  type Draft,
  emptyDraft,
  type Field,
  isNeeded,
  KINDS,
  type Kind,
  offeredKinds,
  plainForm,
  problemWith,
  ROW_COLUMNS,
  readAs,
  readNumber,
  shownFields,
  todayIn,
  tradeRow,
} from "./trade";

const day = dayFromDate({ year: 2026, month: 12, day: 10 });

// The sheet's own list in each language: all fifteen types, in its order.
const KO = [
  "입금",
  "출금",
  "매수",
  "매도",
  "배당",
  "이자",
  "외화 사기",
  "외화 팔기",
  "분할",
  "수수료",
  "옮기기",
  "자본 반환",
  "합병·종목 변경",
  "스핀오프",
  "인적분할",
];
const EN = [
  "Deposit",
  "Withdrawal",
  "Buy",
  "Sell",
  "Dividend",
  "Interest",
  "Buy currency",
  "Sell currency",
  "Split",
  "Fee",
  "Transfer",
  "Return of capital",
  "Merger",
  "Spin-off",
  "Demerger",
];

// What each type shows besides the date, account and note: #70's table, with
// the template's colouring where #70 is silent on fees and tax (#47).
const TABLE: Record<Kind, { needed: Field[]; optional: Field[] }> = {
  deposit: { needed: ["amount"], optional: ["currency"] },
  withdrawal: { needed: ["amount"], optional: ["currency"] },
  buy: {
    needed: ["code", "quantity", "amount"],
    optional: ["currency", "fee"],
  },
  sell: {
    needed: ["code", "quantity", "amount"],
    optional: ["currency", "fee"],
  },
  dividend: { needed: ["code", "amount"], optional: ["currency", "fee"] },
  interest: { needed: ["amount"], optional: ["currency", "fee"] },
  fx_buy: {
    needed: ["code", "quantity", "amount"],
    optional: ["currency", "fee"],
  },
  fx_sell: {
    needed: ["code", "quantity", "amount"],
    optional: ["currency", "fee"],
  },
  split: { needed: ["code", "quantity"], optional: [] },
};

test.each([
  ["Korean", KO],
  ["English", EN],
])(
  "the nine known types are offered from a %s sheet's fifteen words",
  (_, listed) => {
    const offered = offeredKinds(listed);
    expect(offered.map((one) => one.kind)).toEqual([...KINDS]);
    // Each is shown as the sheet wrote it, so the row can carry the same word.
    expect(offered.map((one) => one.word)).toEqual(listed.slice(0, 9));
  },
);

test("a word the table does not know is not offered", () => {
  const listed = [...KO.slice(9), "Fee", null, 5, "", "  ", "입금 "];
  // Only the padded Deposit is known, and it is offered as the sheet's word.
  expect(offeredKinds(listed)).toEqual([{ kind: "deposit", word: "입금" }]);
});

test("a word listed twice is offered once", () => {
  expect(offeredKinds(["Buy", "Buy"])).toHaveLength(1);
});

test.each(KINDS)("%s shows exactly its table's fields", (kind) => {
  const { needed, optional } = TABLE[kind];
  expect(new Set(shownFields(kind))).toEqual(new Set([...needed, ...optional]));
  for (const field of shownFields(kind)) {
    expect(isNeeded(kind, field)).toBe(needed.includes(field));
  }
});

test("fields are shown in the sheet's column order", () => {
  expect(shownFields("buy")).toEqual([
    "code",
    "currency",
    "quantity",
    "amount",
    "fee",
  ]);
});

test("a Deposit shows no quantity or code, and a Split no money", () => {
  expect(shownFields("deposit")).toEqual(["currency", "amount"]);
  expect(shownFields("split")).toEqual(["code", "quantity"]);
});

test.each([
  ["1,300,000.50", 1300000.5],
  ["1.300.000,50", 1300000.5],
  ["2,5", 2.5],
  ["1,500", 1500],
  ["1.500", 1.5],
  ["2.345", 2.345],
  ["1.300.000", 1300000],
  ["0,500", 0.5],
  ["1234,567", 1234.567],
  [" 12 ", 12],
  [".5", 0.5],
])("%s is read as %s", (text, value) => {
  expect(readNumber(text)).toBe(value);
});

test.each(["", "abc", "1,2,3", "1.2.3", "1,300.5,0", "5,", "1e5", "--1", "."])(
  "%j is not a number",
  (text) => expect(readNumber(text)).toBeUndefined(),
);

test("a minus sign is read only when it is allowed", () => {
  expect(readNumber("-2", true)).toBe(-2);
  expect(readNumber("-1,500", true)).toBe(-1500);
  expect(readNumber("-2")).toBeUndefined();
});

test("a text that would not be held as typed is not a number", () => {
  // Too long for a double: no Infinity, no silent rounding, no "read as 0".
  for (const text of [
    "9".repeat(400),
    "12345678901234567890123",
    "0.1234567890123456789",
    "0.0000000000000000000001",
  ]) {
    expect(readNumber(text)).toBeUndefined();
    expect(readAs(text)).toBeUndefined();
  }
  expect(readNumber("123456789012345")).toBe(123456789012345);
  expect(readNumber("0.00000000000000000001")).toBe(1e-20);
});

test("a space inside a number is not dropped, and a zero is never -0", () => {
  expect(readNumber("1 500")).toBeUndefined();
  expect(readNumber("- 2", true)).toBeUndefined();
  expect(Object.is(readNumber("-0", true), 0)).toBe(true);
  expect(readNumber("0.500.000")).toBeUndefined();
  expect(readAs("-1,500", true)).toBe("-1500");
});

test("the plain form has no thousands mark, a point for the decimal, no exponent", () => {
  expect(plainForm(1300000.5)).toBe("1300000.5");
  expect(plainForm(0.0000001)).toBe("0.0000001");
  expect(plainForm(1e21)).toBe("1000000000000000000000");
});

test.each([
  ["1,500", "1500"],
  ["1.500", "1.5"],
  ["2,5", "2.5"],
  ["1,300,000.50", "1300000.5"],
  ["1.300.000,50", "1300000.5"],
])("%s shows it was read as %s", (text, plain) => {
  expect(readAs(text)).toBe(plain);
});

test.each(["2.5", "1500", "0.25"])(
  "%s was read as typed, so nothing is shown",
  (text) => {
    expect(readAs(text)).toBeUndefined();
  },
);

test("nothing is shown for a text that is not a number", () => {
  expect(readAs("abc")).toBeUndefined();
});

// May it be saved, on a sheet that lists every type.
const can = (draft: Draft) => canSave(draft, offeredKinds(EN));

// Every field filled, as a person might have before changing the type.
const filled = (kind: Kind): Draft => ({
  ...emptyDraft(day),
  kind,
  account: "ISA",
  code: "005930",
  currency: "krw",
  quantity: "10",
  amount: "1,300,000.50",
  fee: "500",
  note: "n",
});

test("the row has as many columns as the contract's owl_trades", () => {
  expect(ROW_COLUMNS).toBe(contract.names.owl_trades.cols);
});

test.each(KINDS)(
  "%s leaves the cells of fields it does not show empty",
  (kind) => {
    const row = tradeRow(filled(kind), offeredKinds(EN));
    const [, order, , id, , code, currency, quantity, amount, fee, to] = row;
    expect(row).toHaveLength(ROW_COLUMNS);
    // The hidden Order and ID, and To account, are never written here.
    expect([order, id, to]).toEqual([null, null, null]);
    const cells = { code, currency, quantity, amount, fee };
    for (const field of Object.keys(cells) as Field[]) {
      expect(cells[field] === null).toBe(!shownFields(kind).includes(field));
    }
  },
);

test("the type is written as the sheet's word, the day as its number", () => {
  const row = tradeRow(filled("buy"), offeredKinds(KO));
  expect(row).toEqual([
    day,
    null,
    "ISA",
    null,
    "매수",
    "005930",
    "KRW",
    10,
    1300000.5,
    500,
    null,
    "n",
  ]);
});

test("the result is the sheet's word in the sheet's language, whatever the screen's", () => {
  expect(tradeRow(filled("deposit"), offeredKinds(KO))[4]).toBe("입금");
  expect(tradeRow(filled("deposit"), offeredKinds(EN))[4]).toBe("Deposit");
});

test("a Buy currency puts the bought currency in code and the paid one in currency", () => {
  const draft = {
    ...emptyDraft(day),
    kind: "fx_buy" as const,
    code: "usd",
    currency: "krw",
    quantity: "1,000",
    amount: "1,300,000",
  };
  expect(tradeRow(draft, offeredKinds(EN)).slice(4, 9)).toEqual([
    "Buy currency",
    "USD",
    "KRW",
    1000,
    1300000,
  ]);
  // One foreign currency paid for another.
  const euro = { ...draft, code: "eur", currency: "usd", quantity: "920" };
  expect(tradeRow(euro, offeredKinds(EN)).slice(5, 9)).toEqual([
    "EUR",
    "USD",
    920,
    1300000,
  ]);
});

test("a stock's code keeps its leading zeros as text", () => {
  expect(tradeRow(filled("buy"), offeredKinds(EN))[5]).toBe("005930");
});

test("changing the type keeps the shared fields and drops the rest from the row", () => {
  const kinds = offeredKinds(EN);
  const buy = filled("buy");
  expect(tradeRow({ ...buy, kind: "deposit" }, kinds)).toEqual([
    day,
    null,
    "ISA",
    null,
    "Deposit",
    null,
    "KRW",
    null,
    1300000.5,
    null,
    null,
    "n",
  ]);
  // Back again: what was typed is still there.
  expect(tradeRow({ ...buy, kind: "buy" }, kinds)).toEqual(
    tradeRow(buy, kinds),
  );
});

test("a split's quantity may be below zero, and nothing else", () => {
  const split = { ...emptyDraft(day), kind: "split" as const, code: "A" };
  expect(can({ ...split, quantity: "-5" }).ok).toBe(true);
  expect(tradeRow({ ...split, quantity: "-5" }, offeredKinds(EN))[7]).toBe(-5);
  const buy = { ...filled("buy"), quantity: "-5" };
  expect(problemWith(buy, "quantity")).toBe("notNumber");
});

test("nothing works out the amount from quantity and price", () => {
  const draft = { ...filled("buy"), amount: "" };
  expect(problemWith(draft, "amount")).toBe("empty");
  expect(can(draft).ok).toBe(false);
});

test("a row is refused for a draft that may not be saved", () => {
  const kinds = offeredKinds(EN);
  expect(() => tradeRow({ ...filled("buy"), amount: "" }, kinds)).toThrow();
  expect(() =>
    tradeRow({ ...filled("buy"), date: undefined }, kinds),
  ).toThrow();
  expect(() =>
    tradeRow({ ...filled("buy"), kind: undefined }, kinds),
  ).toThrow();
  // A type the sheet does not list is not one to write.
  expect(() => tradeRow(filled("split"), offeredKinds(["Buy"]))).toThrow();
});

test("save is refused only for the date, the type and the type's needed fields", () => {
  expect(can(emptyDraft(day)).stops).toEqual(["kind"]);
  expect(can({ ...emptyDraft(), kind: "deposit", amount: "5" }).stops).toEqual([
    "date",
  ]);
  // A Deposit needs only its amount: no code, quantity or currency.
  expect(can({ ...emptyDraft(day), kind: "deposit", amount: "5" }).ok).toBe(
    true,
  );
  expect(can({ ...emptyDraft(day), kind: "deposit" }).stops).toEqual([
    "amount",
  ]);
  expect(can({ ...emptyDraft(day), kind: "buy" }).stops).toEqual([
    "code",
    "quantity",
    "amount",
  ]);
  expect(can({ ...emptyDraft(day), kind: "split" }).stops).toEqual([
    "code",
    "quantity",
  ]);
  // Whether a code exists or what is held is not asked.
  expect(
    can({ ...emptyDraft(day), kind: "dividend", code: "ZZZ", amount: "1" }).ok,
  ).toBe(true);
});

test("an empty needed field has a problem until it is filled", () => {
  const draft = { ...emptyDraft(day), kind: "buy" as const };
  expect(problemWith(draft, "code")).toBe("empty");
  expect(problemWith({ ...draft, code: "AAPL" }, "code")).toBeUndefined();
  // An optional field may stay empty, and a field the type does not show is
  // never a problem.
  expect(problemWith(draft, "fee")).toBeUndefined();
  expect(problemWith({ ...draft, kind: "deposit" }, "code")).toBeUndefined();
});

test("a text that is not a number is a problem, in an optional field too", () => {
  const draft = { ...filled("buy"), fee: "" };
  expect(problemWith({ ...draft, amount: "abc" }, "amount")).toBe("notNumber");
  expect(problemWith({ ...draft, fee: "x" }, "fee")).toBe("notNumber");
  expect(can({ ...draft, fee: "x" }).stops).toEqual(["fee"]);
  expect(can(draft).ok).toBe(true);
});

test("a date that is no day number is no date, any past day is one", () => {
  for (const date of [Number.NaN, 1.5, 0, -3, Number.POSITIVE_INFINITY]) {
    expect(problemWith({ ...filled("buy"), date }, "date")).toBe("empty");
    expect(can({ ...filled("buy"), date }).stops).toEqual(["date"]);
  }
  const past = dayFromDate({ year: 1999, month: 1, day: 2 });
  expect(can({ ...filled("buy"), date: past }).ok).toBe(true);
});

test("a type the sheet does not list may not be saved, and a row is not made", () => {
  // The sheet lists only Buy; the draft is a split.
  const kinds = offeredKinds(["Buy"]);
  expect(canSave(filled("split"), kinds).stops).toEqual(["kind"]);
  expect(canSave(filled("buy"), kinds).ok).toBe(true);
  expect(() => tradeRow(filled("split"), kinds)).toThrow();
});

test("a time zone the device does not know gives the device's own day", () => {
  const now = new Date("2026-12-09T20:00:00Z");
  const own = new Intl.DateTimeFormat("en-CA", {
    year: "numeric",
    month: "numeric",
    day: "numeric",
  }).formatToParts(now);
  const at = (type: string) =>
    Number(own.find((one) => one.type === type)?.value);
  const mine = dayFromDate({
    year: at("year"),
    month: at("month"),
    day: at("day"),
  });
  expect(todayIn("", now)).toBe(mine);
  expect(todayIn("Mars/Olympus_Mons", now)).toBe(mine);
});

test("today is the day in the sheet's zone, not the phone's", () => {
  // 20:00 UTC on 9 December is already 10 December in Seoul, still the 9th in New York.
  const now = new Date("2026-12-09T20:00:00Z");
  expect(todayIn("Asia/Seoul", now)).toBe(day);
  expect(todayIn("America/New_York", now)).toBe(day - 1);
});
