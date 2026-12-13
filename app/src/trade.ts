// One trade row, made from what a person typed (#176). No screen is here: the
// form shows the fields, asks this file whether the row may be saved, and hands
// the row to the save step (#177). Nothing is written to the sheet from here.
import { dayFromDate } from "./format";
import type { Value } from "./sheets";
import type { Language } from "./words";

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
const KIND_WORDS: Record<Language, Record<Kind, string>> = {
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

const BY_WORD = new Map<string, Kind>(
  Object.values(KIND_WORDS).flatMap((words) =>
    KINDS.map((kind) => [words[kind], kind] as const),
  ),
);

// The code of a sheet's type word, in any language's word; none for a word
// the app does not know.
export const kindOf = (word: string): Kind | undefined =>
  BY_WORD.get(word.trim());

// A type's word in a language the template is built in.
export const kindWord = (kind: Kind, language: Language): string =>
  KIND_WORDS[language][kind];

// The types to offer, from the words `owl_kinds` lists: each word matched to a
// code by any language's word, and kept as the sheet wrote it, so the row
// written carries the sheet's own word. A word with no code is left out.
export function offeredKinds(listed: readonly Value[]): Offered[] {
  const offered: Offered[] = [];
  for (const cell of listed) {
    const word = typeof cell === "string" ? cell.trim() : "";
    const kind = kindOf(word);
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
export function readAs(
  text: string,
  negative = false,
  away = false,
): string | undefined {
  const value = readNumber(text, negative);
  if (value === undefined) return undefined;
  const plain = plainForm(away ? awayFrom(value) : value);
  return plain === text.trim() ? undefined : plain;
}

export const NUMBERS: readonly Field[] = ["quantity", "amount", "fee"];

// A reverse split's shares go, whether or not a minus was typed; none is 0.
const awayFrom = (n: number) => -Math.abs(n) || 0;

// Whether this field's number is a reverse split's quantity (#176).
export const takenAway = (draft: Draft, field: Field) =>
  draft.kind === "split" && field === "quantity" && draft.reverse === true;

// A reverse split takes shares away, so only a split's quantity may be below 0.
export const mayBeNegative = (kind: Kind, field: Field) =>
  kind === "split" && field === "quantity";

// What was typed or chosen, as text; the numbers stay text until `tradeRow`.
export type Draft = {
  kind?: Kind | undefined;
  // The day number, as the sheet counts days (format.ts).
  date?: number | undefined;
  account: string;
  code: string;
  currency: string;
  quantity: string;
  amount: string;
  fee: string;
  note: string;
  // A split's shares are taken away (a reverse split). Decided 2026-12-10: the
  // Samsung keyboard's number pad has no minus, so the sign is a choice (#176).
  reverse?: boolean;
};

export const emptyDraft = (date?: number): Draft => ({
  date,
  account: "",
  code: "",
  currency: "",
  quantity: "",
  amount: "",
  fee: "",
  note: "",
});

// The day the device's clock gives in the sheet's time zone, as a day number:
// near midnight, or abroad, it is not the phone's own day. A zone the device
// does not know (an empty or misspelt name) gives the device's own day rather
// than no form at all.
export function todayIn(zone: string, now: Date): number {
  const format = (timeZone: string | undefined) =>
    new Intl.DateTimeFormat("en-CA", {
      timeZone,
      year: "numeric",
      month: "numeric",
      day: "numeric",
    }).formatToParts(now);
  let parts: Intl.DateTimeFormatPart[];
  try {
    parts = format(zone);
  } catch (error) {
    if (!(error instanceof RangeError)) throw error;
    parts = format(undefined);
  }
  const part = (type: string) =>
    Number(parts.find((one) => one.type === type)?.value);
  return dayFromDate({
    year: part("year"),
    month: part("month"),
    day: part("day"),
  });
}

export type Problem = "empty" | "notNumber";
export type Part = "date" | "kind" | Field;

// What is wrong with one part of the draft, for the message under it when it
// is left. Only the date, the type and what the type needs are asked for; a
// number typed in an optional field must still be a number.
export function problemWith(draft: Draft, part: Part): Problem | undefined {
  // A day number is a whole number above 0, any past day (a broken date input
  // gives NaN or a fraction, which is no date).
  if (part === "date") {
    const { date } = draft;
    return date !== undefined && Number.isInteger(date) && date > 0
      ? undefined
      : "empty";
  }
  if (part === "kind") return draft.kind === undefined ? "empty" : undefined;
  const { kind } = draft;
  if (kind === undefined || !shownFields(kind).includes(part)) return undefined;
  const text = draft[part].trim();
  if (text === "") return isNeeded(kind, part) ? "empty" : undefined;
  if (
    NUMBERS.includes(part) &&
    readNumber(text, mayBeNegative(kind, part)) === undefined
  ) {
    return "notNumber";
  }
  return undefined;
}

// Whether the row may be saved, and the parts that stop it. `kinds` is
// `offeredKinds`' answer: a type the sheet does not list is no type to write,
// so `canSave` and `tradeRow` agree.
export function canSave(
  draft: Draft,
  kinds: readonly Offered[],
): { ok: boolean; stops: Part[] } {
  const parts: Part[] = [
    "date",
    "kind",
    ...(draft.kind ? shownFields(draft.kind) : []),
  ];
  const stops = parts.filter(
    (part) =>
      problemWith(draft, part) !== undefined ||
      (part === "kind" && !kinds.some((one) => one.kind === draft.kind)),
  );
  return { ok: stops.length === 0, stops };
}

// The columns of `owl_trades`, in the contract's order: day, order (hidden),
// account, ID (hidden), type, code, currency, quantity, amount, fee, to
// account, note. The app asks for no order and writes no ID here, so those and
// the unused cells are empty (#176, #70, #72).
export const ROW_COLUMNS = 12;

// The row for a draft that may be saved: the day as its number, numbers as
// numbers, the type as the sheet's word, and the cells of fields the type does
// not show empty, whatever was typed in them before the type changed. `kinds`
// is `offeredKinds`' answer. Nothing is worked out from quantity and price.
export function tradeRow(draft: Draft, kinds: readonly Offered[]): Value[] {
  const { kind, date } = draft;
  const word = kinds.find((one) => one.kind === kind)?.word;
  if (
    kind === undefined ||
    date === undefined ||
    word === undefined ||
    !canSave(draft, kinds).ok
  ) {
    throw new Error("a row needs a day, an offered type and its needed fields");
  }
  return rowOf({ ...draft, kind }, word);
}

// A draft's twelve cells, `word` the type's, with nothing asked of them: an
// edit (#179) then puts back the cells it does not change.
export function rowOf(draft: Draft & { kind: Kind }, word: string): Value[] {
  const { kind, date } = draft;
  const shown = shownFields(kind);
  const cell = (field: Field): Value => {
    const typed = draft[field].trim();
    if (!shown.includes(field) || typed === "") return null;
    if (NUMBERS.includes(field)) {
      const n = readNumber(typed, mayBeNegative(kind, field));
      if (n === undefined) return null;
      return takenAway(draft, field) ? awayFrom(n) : n;
    }
    // A currency is a typed three-letter code, and a code of a currency row is
    // one too; any other code keeps its leading zeros, as text.
    const isCurrency =
      field === "currency" || kind === "fx_buy" || kind === "fx_sell";
    return isCurrency ? typed.toUpperCase() : typed;
  };
  const optional = (value: string): Value => value.trim() || null;
  return [
    date ?? null,
    null,
    optional(draft.account),
    null,
    word,
    cell("code"),
    cell("currency"),
    cell("quantity"),
    cell("amount"),
    cell("fee"),
    null,
    optional(draft.note),
  ];
}
