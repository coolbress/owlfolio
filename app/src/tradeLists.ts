// What the add-a-trade form takes from the sheet (#176): the types it lists,
// the accounts and the currencies, each a column read by name.
import type { Values } from "./homeFigures";
import type { Value } from "./sheets";
import { type Offered, offeredKinds } from "./trade";

export const FORM_NAMES = [
  "owl_kinds",
  "owl_accounts",
  "owl_currency_list",
] as const;

export type FormLists = {
  kinds: Offered[];
  // Offered as buttons under their field; either may be empty, and the field
  // is then plain text.
  accounts: string[];
  currencies: string[];
};

// The cells of a name's first column; none when the sheet lacks the name.
function column(values: Values, name: string): Value[] {
  const got = values[name];
  return got === undefined || got === "missing"
    ? []
    : got.map((row) => row[0] ?? null);
}

// Each text once, as written but for the edges, in the sheet's order. A number
// is an account's name too (an account written as 1234).
function texts(cells: Value[], change = (text: string) => text): string[] {
  const seen = new Set<string>();
  for (const cell of cells) {
    if (typeof cell !== "string" && typeof cell !== "number") continue;
    const text = change(String(cell).trim());
    if (text !== "") seen.add(text);
  }
  return [...seen];
}

// `undefined` when the sheet lists no type the app knows: a row needs the
// sheet's own type word, so there is no form to draw (decided 2026-12-10). A
// missing or empty account or currency list does not stop the form.
export function readLists(values: Values): FormLists | undefined {
  const kinds = offeredKinds(column(values, "owl_kinds"));
  if (kinds.length === 0) return undefined;
  return {
    kinds,
    accounts: texts(column(values, "owl_accounts")),
    // A currency is written in capitals, as the row will hold it.
    currencies: texts(column(values, "owl_currency_list"), (text) =>
      text.toUpperCase(),
    ),
  };
}
