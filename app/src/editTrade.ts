// A trade of the sheet opened to be edited (#179), with no screen: its row as
// the form's input, or why it is read-only.
import type { Values } from "./homeFigures";
import type { Value } from "./sheets";
import {
  type Draft,
  type Field,
  type Kind,
  kindOf,
  mayBeNegative,
  plainForm,
  ROW_COLUMNS,
  shownFields,
} from "./trade";
import { idOf, sharedIds } from "./trades";

// Column positions in `owl_trades`, as `docs/builder/app-contract.md` lists
// them. The hidden Order and the ID are the write module's.
const COL = { date: 0, account: 2, kind: 4, to: 10, note: 11 } as const;
const FIELD_COL: Record<Field, number> = {
  code: 5,
  currency: 6,
  quantity: 7,
  amount: 8,
  fee: 9,
};

// The cells a type may leave unused, `to` the To account no form field shows.
export type Unused = Field | "to";

// Why a trade is read-only.
export type Blocked =
  // A type word the app does not know, or none.
  | { why: "kind" | "noKind" }
  // Another trade holds its ID, a formula gives it, or it has none yet.
  | { why: "shared" | "formula" | "noId" }
  // These cells hold something, and the type does not use them.
  | { why: "unused"; cells: readonly Unused[] };

export type Opened = {
  // The row's twelve cells as read: what a save says the app showed.
  cells: Value[];
  id?: string;
} & ({ draft: Draft } | { blocked: Blocked });

const isBlank = (cell: Value | undefined) =>
  cell === null ||
  cell === undefined ||
  (typeof cell === "string" && cell.trim() === "");

// A cell as a field shows it. A number has at most the 15 digits a person may
// type (`readNumber`), so one worked out by a formula reads back as a number.
const asText = (cell: Value | undefined) =>
  typeof cell === "number"
    ? plainForm(Number(cell.toPrecision(15)))
    : String(cell ?? "");

// A row as the form's input, its type known.
function draftOf(cells: readonly Value[], kind: Kind): Draft {
  const date = cells[COL.date];
  const shown = shownFields(kind);
  const field = (name: Field) =>
    shown.includes(name) ? asText(cells[FIELD_COL[name]]) : "";
  const draft: Draft = {
    kind,
    // A time of day is not the form's; a date that is text has no day.
    date: typeof date === "number" ? Math.floor(date) : undefined,
    account: asText(cells[COL.account]),
    code: field("code"),
    currency: field("currency"),
    quantity: field("quantity"),
    amount: field("amount"),
    fee: field("fee"),
    note: asText(cells[COL.note]),
  };
  // Shares a split takes away: the form's choice gives the sign (#176).
  const shares = cells[FIELD_COL.quantity];
  const away =
    mayBeNegative(kind, "quantity") && typeof shares === "number" && shares < 0;
  return away ? { ...draft, quantity: asText(-shares), reverse: true } : draft;
}

// A trade row opened. `by` is why its ID cannot be relied on, if it cannot.
export function openRow(
  row: readonly Value[],
  by?: "shared" | "formula",
): Opened {
  const cells = Array.from({ length: ROW_COLUMNS }, (_, c) => row[c] ?? null);
  const id = cells[3];
  const opened = { cells, ...(typeof id === "string" && id !== "" && { id }) };
  const blocked = (why: Blocked): Opened => ({ ...opened, blocked: why });
  if (by) return blocked({ why: by });
  if (!("id" in opened)) return blocked({ why: "noId" });
  const word = cells[COL.kind];
  if (isBlank(word)) return blocked({ why: "noKind" });
  const kind = kindOf(String(word));
  if (!kind) return blocked({ why: "kind" });
  const used = shownFields(kind);
  const unused: Unused[] = (Object.keys(FIELD_COL) as Field[]).filter(
    (field) => !used.includes(field) && !isBlank(cells[FIELD_COL[field]]),
  );
  if (!isBlank(cells[COL.to])) unused.push("to");
  if (unused.length > 0) return blocked({ why: "unused", cells: unused });
  return { ...opened, draft: draftOf(cells, kind) };
}

// The trade on the read's row `index`. `formulas` are the IDs, in upper case,
// whose cell was found holding a formula.
export function openTrade(
  values: Values,
  index: number,
  formulas: ReadonlySet<string> = new Set(),
): Opened | undefined {
  const rows = values.owl_trades;
  const row = Array.isArray(rows) ? rows[index] : undefined;
  if (!Array.isArray(rows) || !row) return undefined;
  const id = idOf(row) ?? "";
  if (sharedIds(rows).has(id)) return openRow(row, "shared");
  return openRow(row, formulas.has(id) ? "formula" : undefined);
}
