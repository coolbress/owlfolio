// One trade row, made from what a person typed (#176). No screen is here: the
// form shows the fields, asks this file whether the row may be saved, and hands
// the row to the save step (#177). Nothing is written to the sheet from here.
import type { Value } from "./sheets";

// The types the app works out today, by the template's internal code, in the
// order the sheet's type list gives them. A word of `owl_kinds` with no code
// here is not offered (#75's types wait until the template works them out).
export const KINDS = [
  "deposit",
  "withdrawal",
  "buy",
  "sell",
  "dividend",
  "interest",
  "fx_buy",
  "fx_sell",
  "split",
] as const;
export type Kind = (typeof KINDS)[number];

// The sheet's word for each type, in each language the template is built in.
// Copied from `KIND_NAMES` in the template's labels.py (Korean) and
// labels_en.py (English): a word changed there must change here, or that type
// is no longer offered.
const KIND_WORDS: Record<string, Record<Kind, string>> = {
  ko: {
    deposit: "입금",
    withdrawal: "출금",
    buy: "매수",
    sell: "매도",
    dividend: "배당",
    interest: "이자",
    fx_buy: "외화 사기",
    fx_sell: "외화 팔기",
    split: "분할",
  },
  en: {
    deposit: "Deposit",
    withdrawal: "Withdrawal",
    buy: "Buy",
    sell: "Sell",
    dividend: "Dividend",
    interest: "Interest",
    fx_buy: "Buy currency",
    fx_sell: "Sell currency",
    split: "Split",
  },
};

export type Offered = { kind: Kind; word: string };

// The types to offer, from the words `owl_kinds` lists: each word matched to a
// code by any language's word, shown as the sheet wrote it, so the row written
// carries the sheet's own word. A word with no code is left out.
export function offeredKinds(listed: readonly Value[]): Offered[] {
  const byWord = new Map<string, Kind>();
  for (const words of Object.values(KIND_WORDS)) {
    for (const kind of KINDS) byWord.set(words[kind], kind);
  }
  const offered: Offered[] = [];
  for (const cell of listed) {
    const word = typeof cell === "string" ? cell.trim() : "";
    const kind = byWord.get(word);
    if (kind && !offered.some((one) => one.kind === kind)) {
      offered.push({ kind, word });
    }
  }
  return offered;
}

// The fields a type shows besides the date, account and note, which every type
// has. `needed` must be filled to save; `optional` may be left empty (#47's
// colouring, `ROLES` in the template's inputs.py: a currency left empty is the
// base, fees and tax are optional).
export type Field = "code" | "currency" | "quantity" | "amount" | "fee";
// The sheet's column order.
const FIELDS: readonly Field[] = [
  "code",
  "currency",
  "quantity",
  "amount",
  "fee",
];

type Roles = { needed: readonly Field[]; optional: readonly Field[] };
// A deposit or a withdrawal: money alone.
const MONEY: Roles = { needed: ["amount"], optional: ["currency"] };
// A buy, a sale, and a currency bought or sold (its code is the currency).
const TRADE: Roles = {
  needed: ["code", "quantity", "amount"],
  optional: ["currency", "fee"],
};

const ROLES: Record<Kind, Roles> = {
  deposit: MONEY,
  withdrawal: MONEY,
  buy: TRADE,
  sell: TRADE,
  dividend: { needed: ["code", "amount"], optional: ["currency", "fee"] },
  interest: { needed: ["amount"], optional: ["currency", "fee"] },
  fx_buy: TRADE,
  fx_sell: TRADE,
  split: { needed: ["code", "quantity"], optional: [] },
};

// The fields shown for a type, in the sheet's column order.
export function shownFields(kind: Kind): Field[] {
  const { needed, optional } = ROLES[kind];
  return FIELDS.filter((f) => needed.includes(f) || optional.includes(f));
}

export function isNeeded(kind: Kind, field: Field): boolean {
  return ROLES[kind].needed.includes(field);
}

const GROUPED = (mark: string) =>
  new RegExp(`^[1-9]\\d{0,2}(?:\\${mark}\\d{3})+$`);

// A double holds 15 significant digits, and `plainForm` shows 20 decimals: a
// text with more would be saved rounded, or shown as 0, with no word of it.
const MAX_DIGITS = 15;
const MAX_DECIMALS = 20;

// The number a typed text means, or nothing when it is not one. Both marks
// present: the last is the decimal mark. A mark repeated is a thousands mark.
// A lone `,` with exactly three digits after it and a non-zero head is a
// thousands mark (`1,500`), else a decimal mark (`2,5`). A lone `.` is always
// the decimal mark (`2.345` is not 2345). A minus sign is read only when the
// caller allows it (a reverse split's quantity).
export function readNumber(text: string, negative = false): number | undefined {
  let rest = text.trim();
  let sign = 1;
  if (rest.startsWith("-")) {
    if (!negative) return undefined;
    sign = -1;
    rest = rest.slice(1);
  }
  if (!/^[\d.,]+$/.test(rest) || !/\d/.test(rest)) return undefined;
  // The number of a plain digit string, or nothing when it would not be held
  // as typed. Never -0.
  const whole = (value: string) => {
    const [int = "", decimals = ""] = value.split(".");
    const digits = (int + decimals).replace(/^0+/, "");
    if (digits.length > MAX_DIGITS || decimals.length > MAX_DECIMALS) {
      return undefined;
    }
    const number = Number(value);
    return number === 0 ? 0 : sign * number;
  };
  const marks = (mark: string) => rest.split(mark).length - 1;
  const comma = rest.lastIndexOf(",");
  const dot = rest.lastIndexOf(".");

  if (comma < 0 && dot < 0) return whole(rest);
  if (comma >= 0 && dot >= 0) {
    const [decimal, group] = comma > dot ? [",", "."] : [".", ","];
    const at = rest.lastIndexOf(decimal);
    const head = rest.slice(0, at);
    const tail = rest.slice(at + 1);
    if (marks(decimal) !== 1 || !/^\d+$/.test(tail)) return undefined;
    if (!GROUPED(group).test(head)) return undefined;
    return whole(`${head.split(group).join("")}.${tail}`);
  }
  const mark = comma >= 0 ? "," : ".";
  if (marks(mark) > 1) {
    return GROUPED(mark).test(rest)
      ? whole(rest.split(mark).join(""))
      : undefined;
  }
  const [head = "", tail = ""] = rest.split(mark);
  if (mark === "," && /^[1-9]\d{0,2}$/.test(head) && /^\d{3}$/.test(tail)) {
    return whole(head + tail);
  }
  if (!/^\d*$/.test(head) || !/^\d+$/.test(tail)) return undefined;
  return whole(`${head || "0"}.${tail}`);
}

// A number written with no thousands mark and `.` as its decimal mark: 1500,
// 2.5, 1300000.5. Never in exponent form.
export function plainForm(value: number): string {
  return value.toLocaleString("en-US", {
    useGrouping: false,
    maximumFractionDigits: 20,
  });
}

// What to show under a number field when it is left (decided 2026-12-10): the
// plain form of the number read, only when it differs from the typed text, so
// `1,500` and `1.500` show theirs and `1500` and `2.5` show nothing. It never
// uses the screen language's grouping, which would look the same to a person
// who meant 1.5 by `1,500`.
export function readAs(text: string, negative = false): string | undefined {
  const value = readNumber(text, negative);
  if (value === undefined) return undefined;
  const plain = plainForm(value);
  return plain === text.trim() ? undefined : plain;
}
