// The save step of the add-a-trade form (#177), with no screen: the row goes to
// write.ts' `save`, which makes the ID, writes and reads the row back; then the
// sheet's own check of that row is read under #153's names. The app judges
// nothing itself: the sheet's message is the only one.
import type { Values } from "./homeFigures";
import type { Read, Value } from "./sheets";
import { ID_COLUMN, ORDER_COLUMN, type openWriter, type Saved } from "./write";

const CHECKS = "owl_trade_checks";
const LEVELS = "owl_trade_check_levels";
export const CHECK_NAMES = [CHECKS, LEVELS] as const;

// The sheet's sentence for the row, as it wrote it.
export type Said = { text: string; level: "problem" | "note" | "plain" };

export type Done =
  // Saved; `unchecked` when the sheet's check of it could not be read.
  | { state: "saved"; id: string; said?: Said; unchecked?: true }
  // Not saved, or not known to be: `id` goes back with the retry.
  | {
      state: "again";
      why: Exclude<Saved["state"], "saved" | "found" | "notGrown" | "other">;
      id?: string;
    }
  // No row could be found for it, nothing written.
  | { state: "notPlaced" }
  // A retry found its first write with other values, and the change to the
  // form's was refused or failed before it was sent: the first values are
  // saved, the form's edit is not.
  | { state: "kept"; id: string }
  | Extract<Saved, { state: "other" }>;

// A saved trade the sheet has a sentence about: the person may save it again
// changed, or keep it as it is (#177).
export const spoken = (
  done: Done | undefined,
): done is Extract<Done, { state: "saved" }> & { said: Said } =>
  done?.state === "saved" && done.said !== undefined;

// What the save step asks of write.ts' writer.
export type Writer = Pick<
  ReturnType<typeof openWriter>,
  "save" | "find" | "edit"
>;
export type Sheet = { read: (names: readonly string[]) => Promise<Read> };

// The check of the block's row `index`: nothing when the row has none, or the
// sheet has no check's name; `unread` when the read failed.
async function checkOf(
  sheet: Sheet,
  index: number,
): Promise<Said | "unread" | undefined> {
  const read = await sheet.read(CHECK_NAMES);
  return read.state === "read" ? saidAt(read.values, index) : "unread";
}

// The same in a read that holds the checks.
export function saidAt(values: Values, index: number): Said | undefined {
  const { [CHECKS]: checks, [LEVELS]: levels } = values;
  const text = Array.isArray(checks) ? checks[index]?.[0] : null;
  if (typeof text !== "string" || text === "") return undefined;
  // A sheet without the codes' name shows every message one way.
  if (!Array.isArray(levels)) return { text, level: "plain" };
  // The contract's codes: 1 a problem, 2 a note.
  return { text, level: levels[index]?.[0] === 1 ? "problem" : "note" };
}

export async function saveTrade(
  writer: Writer,
  sheet: Sheet,
  row: readonly Value[],
  earlier?: string,
): Promise<Done> {
  const saved = await writer.save(row, earlier);
  if (saved.state === "found") {
    const done = await reconcile(writer, saved.id, saved.index, row);
    if (done.state !== "at") return done;
    return checked(sheet, saved.id, done.index);
  }
  if (saved.state !== "saved") {
    // A full block is grown before the trade is written (#183); one that did
    // not grow is a trade the sheet could not be extended for, kept in the
    // form. Which name did not take the rows is the writer's answer: a screen
    // for it is #177's.
    if (saved.state === "notGrown") return { state: "notPlaced" };
    if (saved.state === "other") return saved;
    // Nothing known saved: the form keeps every field, and a retry passes the
    // ID back, so an update that landed unseen is found, never written twice.
    const id = "id" in saved ? saved.id : undefined;
    return { state: "again", why: saved.state, ...(id && { id }) };
  }
  return checked(sheet, saved.id, saved.index);
}

// A saved trade with the sheet's check of its row. Read once, after the
// write's read-back. Measured in #4: a written row's dependent values were
// worked out within a second; whether the check is ready by this read is the
// phone check's to show.
export async function checked(
  sheet: Sheet,
  id: string,
  index: number,
): Promise<Extract<Done, { state: "saved" }>> {
  const said = await checkOf(sheet, index);
  if (said === "unread") return { state: "saved", id, unchecked: true };
  return { state: "saved", id, ...(said && { said }) };
}

// Whether a row of the sheet holds the form's cells, its ID and hidden Order
// aside: both are the write module's, never the form's.
export const same = (cells: readonly Value[], row: readonly Value[]) =>
  row.every(
    (cell, c) =>
      c === ID_COLUMN || c === ORDER_COLUMN || (cells[c] ?? null) === cell,
  );

// A retry found its ID (decided 2026-12-10, #177): the first write landed
// unseen, perhaps with values the person has since edited. Equal, it is saved;
// otherwise the row is changed to the form's values only if it still shows
// what was found, and read back. A refused or failed change keeps the first
// values, and the form says so: never "saved" over values that differ.
async function reconcile(
  writer: Writer,
  id: string,
  index: number,
  row: readonly Value[],
): Promise<{ state: "at"; index: number } | Done> {
  const lookup = await writer.find(id);
  if (lookup.state === "other") return lookup;
  // Gone since: not saved after all, and the next retry writes it with its ID.
  const why = lookup.state === "found" ? "failed" : lookup.state;
  const gone = { state: "again", why, id } as const;
  if (lookup.state !== "found") return gone;
  const at = lookup.rows.find((one) => one.index === index) ?? lookup.rows[0];
  if (!at) return gone;
  // `at`: the trade holds the form's values on that row of the block.
  if (same(at.cells, row)) return { state: "at", index: at.index };
  const edited = await writer.edit(id, at.cells, row);
  if (edited.state === "other") return edited;
  if (edited.state === "gone") return gone;
  if (edited.state === "edited" && edited.differs.length === 0) {
    return { state: "at", index: edited.index };
  }
  // The change may have landed, whole or in part: what the row holds is not
  // known, so neither "saved" nor "first values" is said. The next retry
  // compares again.
  if (edited.state === "edited" || "written" in edited) {
    return { state: "again", why: "failed", id };
  }
  // Refused, or failed before anything was sent: the first values stand.
  return { state: "kept", id };
}
