import { expect, test } from "vitest";
import {
  type Field,
  isNeeded,
  KINDS,
  type Kind,
  offeredKinds,
  plainForm,
  readAs,
  readNumber,
  shownFields,
} from "./trade";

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
