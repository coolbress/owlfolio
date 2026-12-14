// The answers of the module that writes cells (#168): one type for each
// kind of write, in the words `openWriter` and its callers share.
import type { Value } from "./sheets";

export type Trouble = "signedOut" | "busy" | "unreachable" | "failed";

// Another contract version, or none (`sheet` absent): nothing written.
export type Other = { state: "other"; sheet?: number; app: number };

export type Checked =
  | { state: "checked"; missing: string[] }
  | Other
  | { state: Trouble };

export type Saved =
  // On the block's row `index`, after `retries` rows another write took.
  | { state: "saved"; id: string; index: number; retries: number }
  // A retry's ID was already on row `index` (counted from the block's first
  // row, as the sheet has it): nothing written.
  | { state: "found"; id: string; index: number }
  // Another write took each of three rows: nothing of this trade is saved.
  | { state: "lost"; id: string }
  // The block had no blank row, and it did not grow (#183): nothing of this
  // trade is written. `name` is the name that did not take the new rows, the
  // trades' or one of their checks'.
  | { state: "notGrown"; name: string }
  | Other
  // A save is still running on this device: nothing written.
  | { state: "saving" }
  // With `id` once an update was sent: it may have landed unseen, so a retry
  // looks for this ID before writing (#168, step 6).
  | { state: Trouble; id?: string };

// A trade row of a fresh read: where it is, counted from the block's first row,
// and its cells as the screens show them.
export type Row = { index: number; cells: Value[] };

// Every row holding the ID: none when the trade is gone, two when a copied row
// shares it.
export type Found =
  | { state: "found"; rows: Row[] }
  | Other
  | { state: Trouble };

export type Edited =
  // Written, and read back: `differs` names each cell that read back
  // otherwise, as when another write lands in between: an emptied trade's by
  // its column, another name's as the sheet names it (`E4`). None for a
  // trade's edit, which answers `moved` then.
  | { state: "edited"; index: number; row: Value[]; differs: string[] }
  // No row holding the ID still shows what the app showed: nothing written.
  | { state: "changed"; rows: Row[] }
  // No row holds the ID: nothing written.
  | { state: "gone" }
  // These rows hold the ID and all show what the app showed: nothing written,
  // since which one the person meant is unknown. An emptying answers it for
  // every row holding the ID, whatever the others show (#180).
  | { state: "shared"; indexes: number[] }
  // Only rows below the write name hold the ID and show what the app showed:
  // nothing written, since a write there is outside the name.
  | { state: "outside"; indexes: number[] }
  // A trade's cells to be written, or its ID cell, hold a formula: the
  // person's, nothing written. `columns` count from the block's first (#179);
  // an emptying writes all twelve (decided 2026-12-13, #180).
  | { state: "formula"; columns: number[] }
  // The sheet changed during a trade's write, on this row as the sheet numbers
  // it (#179): the trade was moved just before it, as by a sort, and the cells
  // may be on another trade, or an emptying may have cleared another; or a
  // cell an edit wrote reads back otherwise.
  | { state: "moved"; row: number; written: true }
  | Other
  | { state: "saving" }
  // `written` once the update was sent: it may have landed unseen, so a fresh
  // read showing the new values is this edit, not someone else's.
  | { state: Trouble; written?: true };

// A cell to fill only while it is blank, counted from its name's first row and
// column; `null` leaves it blank.
export type Blank = { row: number; column: number; value: Value };

export type Filled =
  // `taken` names each cell a fresh read found filled, left alone; the rest
  // went in one request, and `differs` names each that read back otherwise.
  | { state: "filled"; taken: string[]; differs: string[] }
  | Other
  | { state: "saving" }
  | { state: Trouble; written?: true };

// A new ID and the trade row it was made for, counted from the block's first.
export type Given = { index: number; id: string };

export type Ided =
  // `given` landed on the rows they were made for; `taken` are rows whose ID
  // cell a fresh read found filled, left alone; `moved` are IDs not found
  // after the write on a row holding what was read, reported, never repaired;
  // `formulas` are rows whose ID cell holds a formula, kept, not the app's to
  // edit (#170).
  | {
      state: "ided";
      given: Given[];
      taken: number[];
      moved: Given[];
      formulas: number[];
    }
  | Other
  | { state: "saving" }
  | { state: Trouble; written?: true };

export type Split =
  // Rows sharing an ID (#171): the first in row order keeps it, and each other
  // one inside the block was given a new ID. `given` landed on the rows they
  // were made for; `changed` are copies a fresh read found otherwise than the
  // app showed, or whose first row it did, nothing written; `moved` are IDs
  // not found after the write on a row holding what was read; `outside` are
  // copies below the block (#168) and `formulas` copies whose ID cell holds a
  // formula, never written. `first` is the block's first row as the sheet
  // numbers it, so a copy's row is `first` plus its index (#373).
  | {
      state: "split";
      given: Given[];
      changed: number[];
      moved: Given[];
      outside: number[];
      formulas: number[];
      first: number;
    }
  | Other
  | { state: "saving" }
  | { state: Trouble; written?: true };

// What the app showed of a code's typed price, as its last read gave them: the
// code's settings row and that row's day, or no row when the read had none.
export type PriceShown = { row?: readonly Value[]; day?: Value };

export type Priced =
  // Written to the settings' row `index` and read back; `differs` names each
  // cell that read back otherwise. No index: no price and no row, nothing to
  // write.
  | { state: "priced"; index?: number; differs: string[] }
  // The code's row is not what the app showed, or a row for it came or went:
  // nothing written. `price` is the code's typed price now, none without one.
  | { state: "changed"; price: Value }
  // The code's price or date cell, named in `cells` (`E5`), holds a formula:
  // the person's, nothing written (#170's stance on a formula ID cell).
  | { state: "formula"; cells: string[] }
  // No row for the code and no blank row: nothing written.
  | { state: "full" }
  | Other
  | { state: "saving" }
  | { state: Trouble; written?: true };

// A rate to keep, on row `index` of the currency table (the base's is 0), as
// its currency `code`'s.
export type RateRow = { index: number; rate: number; code: string };

export type Rated =
  // Written, each row on the saved rates' row of its currency.
  | { state: "rated" }
  | Other
  | { state: "saving" }
  | { state: Trouble; written?: true };
