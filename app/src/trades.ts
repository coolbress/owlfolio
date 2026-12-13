// The trade list (#178): every `owl_trades` row that is a trade, by date. It only
// sorts and names; nothing here is worked out from two cells, but for the mark
// on trades whose ID another row holds (#171).
import { formatDate } from "./format";
import type { Values } from "./homeFigures";
import type { Value } from "./sheets";
import { kindOf, kindWord } from "./trade";
import type { Language } from "./words";

export const TRADE_NAMES = ["owl_trades"] as const;

// Column positions inside `owl_trades` (A is 0), as
// `docs/builder/app-contract.md` lists its twelve columns (version 3, #47).
const COL = {
  date: 0, // A
  order: 1, // B, hidden
  account: 2, // C
  id: 3, // D, hidden
  kind: 4, // E
  code: 5, // F
  currency: 6, // G
  quantity: 7, // H
  amount: 8, // I
} as const;

// A figure as read: a number, the text a cell holds instead, or `null` empty.
export type Cell = number | string | null;

export type Listed = {
  // The day number; a date cell holding anything else is its text.
  date: number | string;
  // The type in the screen's language; a word the app does not know, as
  // written.
  kind: string;
  code?: string;
  quantity: Cell;
  amount: Cell;
  // The amount's currency: a blank cell is the base's, as the sheet reads it.
  // Absent on a corporate action, whose cell holds its old code, and when the
  // sheet names no base.
  currency?: string;
  account?: string;
  // Another row holds its ID, as a copied row leaves (#171): not editable
  // until a read finds one row per ID, since an edit by that ID could change
  // the wrong trade.
  shared?: true;
};

// A trade of the list, with its row in the read, by which it opens (#179).
export type Placed = Listed & { index: number };

const text = (value: Value | undefined) =>
  typeof value === "string" && value.trim() !== "" ? value.trim() : undefined;

const cell = (value: Value | undefined): Cell =>
  typeof value === "number" ? value : (text(value) ?? null);

// A name as written: a code or an account typed as 5930 is a name too.
const named = (value: Value | undefined): string | undefined => {
  const got = cell(value);
  return got === null ? undefined : String(got);
};

// The two ways the list runs; the phone keeps the one chosen.
export type Sorting = "newest" | "oldest";

// The types whose currency cell holds the old stock's code (the template's
// `CODE2`), by their words in `KIND_NAMES` of labels.py and labels_en.py. The
// app has no code for them yet, so they are named as written.
const CORPORATE = new Set([
  "Merger",
  "Spin-off",
  "Demerger",
  "합병·종목 변경",
  "스핀오프",
  "인적분할",
]);

// The cells that alone do not make a trade (#354): a trade cleared in the sheet
// can keep its date, and the app gives a row its ID and Order.
const NOT_ENOUGH = new Set<number>([COL.date, COL.order, COL.id]);

// A row is a trade when a cell besides these holds something. Decided
// 2026-12-11: a row with only an account, a currency, a fee, a to account or a
// memo still counts, as the person may be in the middle of typing the trade.
const isTrade = (row: Value[]) =>
  row.some((value, c) => !NOT_ENOUGH.has(c) && cell(value) !== null);

// A row's ID as write.ts matches it: a text, case aside, spaces kept.
export const idOf = (row: readonly Value[]) => {
  const id = row[COL.id];
  return typeof id === "string" && id !== "" ? id.toUpperCase() : undefined;
};

// The trades with no ID, each as one text that changes when its place or a
// cell does (#170).
export const withoutId = (rows: readonly Value[][]): string[] =>
  rows.flatMap((row, index) =>
    isTrade(row) && idOf(row) === undefined
      ? [JSON.stringify([index, row])]
      : [],
  );

// The IDs two or more trades hold, in upper case. A row that is not a trade
// is left out, so a sentence never names a trade alone.
export function sharedIds(rows: readonly Value[][]): Set<string> {
  const seen = new Set<string>();
  const twice = new Set<string>();
  for (const row of rows) {
    const id = isTrade(row) ? idOf(row) : undefined;
    if (id === undefined) continue;
    if (seen.has(id)) twice.add(id);
    seen.add(id);
  }
  return twice;
}

// A trade row as the list names it; `base` is the sheet's base currency.
function listedRow(
  row: Value[],
  base: string | undefined,
  shared: ReadonlySet<string>,
  language: Language,
): Listed {
  const date = row[COL.date];
  const word = text(row[COL.kind]) ?? "";
  const kind = kindOf(word);
  const code = named(row[COL.code]);
  const currency = CORPORATE.has(word)
    ? undefined
    : (text(row[COL.currency]) ?? base);
  const account = named(row[COL.account]);
  const id = idOf(row);
  return {
    date: typeof date === "number" ? date : String(date ?? "").trim(),
    kind: kind ? kindWord(kind, language) : word,
    ...(code !== undefined && { code }),
    quantity: cell(row[COL.quantity]),
    amount: cell(row[COL.amount]),
    ...(currency !== undefined && { currency }),
    ...(account !== undefined && { account }),
    ...(id !== undefined && shared.has(id) && { shared: true as const }),
  };
}

const baseOf = (values: Values) => {
  const gate = values.owl_base_currency;
  return Array.isArray(gate) ? text(gate[0]?.[0]) : undefined;
};

// One trade's cells as the list names them (#180).
export const listedTrade = (
  values: Values,
  cells: Value[],
  language: Language,
): Listed => listedRow(cells, baseOf(values), new Set(), language);

// A trade by its date, type and code.
export const nameOf = ({ date, kind, code }: Listed) =>
  [typeof date === "number" ? formatDate(date) : date, kind, code]
    .filter((part) => part !== undefined && part !== "")
    .join(" ");

// A copy the app's split left sharing its ID, below the block or with a
// formula in its ID cell (#373): its index among the trade rows, the ID it
// held then, in upper case, and its row as the sheet numbers it.
export type Unsplit = { index: number; id: string; row: number };

// The trades whose ID another trade holds, in row order, and how many IDs
// they share (#171): what the screens say until a read finds one row per ID.
// A copy in `unsplit` that still shares its ID is said apart, with its row
// (#373); an ID left with one other trade is then not counted.
export function sharedTrades(
  values: Values,
  language: Language,
  unsplit: readonly Unsplit[] = [],
): {
  trades: Listed[];
  ids: number;
  unsplit: (Listed & { row: number })[];
} {
  const rows = values.owl_trades;
  const shared = Array.isArray(rows) ? sharedIds(rows) : new Set<string>();
  if (!Array.isArray(rows) || shared.size === 0) {
    return { trades: [], ids: 0, unsplit: [] };
  }
  const base = baseOf(values);
  const listed = (row: Value[]) => listedRow(row, base, shared, language);
  // A copy the split named, still holding its shared ID on a trade row.
  const stuck = unsplit.filter(({ index, id }) => {
    const row = rows[index];
    return row && isTrade(row) && idOf(row) === id && shared.has(id);
  });
  const apart = new Set(stuck.map(({ index }) => index));
  const left = rows.flatMap((row, index) =>
    isTrade(row) && !apart.has(index) ? [row] : [],
  );
  const still = sharedIds(left);
  const trades = left.filter((row) => still.has(idOf(row) ?? "")).map(listed);
  return {
    trades,
    ids: still.size,
    unsplit: stuck.map(({ index, row }) => ({
      ...listed(rows[index] ?? []),
      row,
    })),
  };
}

// Each trade row, by date: a row's place in its day as the sheet's
// order puts it, newest first reversing the whole. Rows whose date cell is not
// a date come last, in row order, either way. `undefined` before the trades are
// read; "missing" when the sheet lacks their name, which is not "no trades".
export function readTrades(
  values: Values,
  sorting: Sorting,
  language: Language,
): Placed[] | "missing" | undefined {
  const rows = values.owl_trades;
  if (rows === undefined || rows === "missing") return rows;
  const base = baseOf(values);
  const shared = sharedIds(rows);
  const dated: { trade: Placed; day: number; place: number; row: number }[] =
    [];
  // A date the sheet cannot count: last, in row order, whichever way.
  const undated: Placed[] = [];
  rows.forEach((row, i) => {
    if (!isTrade(row)) return;
    const date = row[COL.date];
    const trade = { ...listedRow(row, base, shared, language), index: i };
    if (typeof date !== "number") undated.push(trade);
    else {
      // INT drops a time of day, as the sheet's order does.
      const day = Math.floor(date);
      dated.push({ trade, day, place: place(row[COL.order]), row: i });
    }
  });
  dated.sort((a, b) => a.day - b.day || a.place - b.place || a.row - b.row);
  const listed = dated.map((one) => one.trade);
  if (sorting === "newest") listed.reverse();
  return [...listed, ...undated];
}

// A row's place in its day, as the sheet's `order_key` counts it: the Order
// cell's whole number from 1 to 99, else 100, after which the row order
// decides. The sheet's next step, the type's rank, is not the list's (#178).
const place = (order: Value | undefined) =>
  typeof order === "number" &&
  Number.isInteger(order) &&
  order >= 1 &&
  order <= 99
    ? order
    : 100;
