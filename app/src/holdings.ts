// The holdings now held (#173): each figure is one cell of `owl_holdings`, by
// the column positions `docs/builder/app-contract.md` tables (#155). Nothing
// here adds or subtracts two cells.
import type { Values } from "./homeFigures";
import type { Value } from "./sheets";

export const HOLDING_NAMES = [
  "owl_holdings",
  "owl_holding_no_quote",
  "owl_ticker_settings",
  "owl_manual_price_dates",
] as const;

// Column positions inside `owl_holdings` (A is 0).
const COL = {
  code: 0, // A
  name: 1, // B
  currency: 2, // C
  manual: 4, // E
  quantity: 5, // F
  average: 6, // G
  price: 7, // H
  today: 8, // I
  value: 16, // Q
  gain: 17, // R
  rate: 18, // S
  weight: 20, // U
  realised: 23, // X
  income: 24, // Y
  rank: 27, // AB
} as const;

// A figure: `null` is a cell with no value (empty, or an error value).
export type Figure = number | null;

export type Holding = {
  code: string;
  // The sheet's name for the code, else the code.
  name: string;
  // The code's currency; absent when the sheet cannot tell it.
  currency?: string;
  // In the base currency.
  value: Figure;
  gain: Figure;
  // A fraction: 0.12 is 12%.
  rate: Figure;
  weight: Figure;
  quantity: Figure;
  // In the code's currency.
  average: Figure;
  price: Figure;
  // Decided 2026-12-10: column I, the price's move; empty with a typed price
  // and with no quote.
  today: Figure;
  realised: Figure;
  income: Figure;
  noQuote: boolean;
  // A typed price: marked, and dated when the sheet has the date's name and
  // a day for that code.
  manual?: { day?: number };
};

const figure = (value: Value | undefined): Figure =>
  typeof value === "number" ? value : null;

const rows = (values: Values, name: string): Value[][] => {
  const got = values[name];
  return got === undefined || got === "missing" ? [] : got;
};

const text = (value: Value | undefined) =>
  typeof value === "string" && value.trim() !== "" ? value.trim() : undefined;

const same = (a: string, b: string) => a.toLowerCase() === b.toLowerCase();

// The day a code's price was typed: the date's row is the settings row of the
// same code, matched as the sheet matches it (trimmed, without regard to case).
// Empty where the sheet has no date name, or no day for the code.
function typedDay(values: Values, code: string): { day?: number } {
  const settings = rows(values, "owl_ticker_settings");
  const at = settings.findIndex((row) => {
    const other = text(row[0]);
    return other !== undefined && same(other, code);
  });
  const day =
    at < 0 ? undefined : rows(values, "owl_manual_price_dates")[at]?.[0];
  return typeof day === "number" && day > 0 ? { day } : {};
}

// Rows held now: a code written and a quantity above 0 (sold-out codes and
// empty slots are not listed). Order: the codes with no quote first, then the
// sheet's rank column (1 the largest); a row the sheet gives no rank to keeps
// its place after the ranked ones.
export function readHoldings(values: Values): Holding[] {
  const noQuote = rows(values, "owl_holding_no_quote");
  const held = rows(values, "owl_holdings").flatMap((row, i) => {
    const code = text(row[COL.code]);
    const quantity = figure(row[COL.quantity]);
    if (code === undefined || quantity === null || quantity <= 0) return [];
    const currency = text(row[COL.currency]);
    const manual = figure(row[COL.manual]) !== null;
    const holding: Holding = {
      code,
      name: text(row[COL.name]) ?? code,
      ...(currency !== undefined && { currency }),
      value: figure(row[COL.value]),
      gain: figure(row[COL.gain]),
      rate: figure(row[COL.rate]),
      weight: figure(row[COL.weight]),
      quantity,
      average: figure(row[COL.average]),
      price: figure(row[COL.price]),
      today: figure(row[COL.today]),
      realised: figure(row[COL.realised]),
      income: figure(row[COL.income]),
      noQuote: noQuote[i]?.[0] === 1,
      ...(manual && { manual: typedDay(values, code) }),
    };
    return [{ holding, row: i, rank: figure(row[COL.rank]) ?? 0 }];
  });
  const order = (rank: number) => (rank > 0 ? rank : Infinity);
  return held
    .sort(
      (a, b) =>
        Number(b.holding.noQuote) - Number(a.holding.noQuote) ||
        order(a.rank) - order(b.rank) ||
        a.row - b.row,
    )
    .map(({ holding }) => holding);
}

// No quote and no typed price: the sheet's 0 stands for a price it could not
// have. A typed 0 is a price: a sheet made since #536 does not mark it "no quote",
// one made before does, so the typed price is still checked here (#505).
export const unpriced = (h: Holding) => h.noQuote && !h.manual;

// The holdings table's three orders (#505), each largest first by the column it
// names. "weight" is the list's own order, save that a typed 0, which the list
// leads with on a sheet made before #536 (a newer sheet does not mark it), goes
// last by its weight of 0. In the other two, a row without a
// value or a price (whose -100% is no gain) goes last.
export const ORDERS = ["weight", "today", "rate"] as const;
export type Order = (typeof ORDERS)[number];

export function ordered(holdings: Holding[], by: Order): Holding[] {
  const of =
    by === "weight"
      ? (h: Holding) => (h.noQuote && h.manual ? 0 : 1)
      : (h: Holding) => (unpriced(h) ? null : h[by]) ?? -Number.MAX_VALUE;
  return [...holdings].sort((a, b) => of(b) - of(a));
}
