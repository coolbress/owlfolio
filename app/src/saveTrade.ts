// The save step of the add-a-trade form (#177), with no screen: the row goes to
// write.ts' `save`, which makes the ID, writes and reads the row back; then the
// sheet's own check of that row is read under #153's names. The app judges
// nothing itself: the sheet's message is the only one.
import type { Read, Value } from "./sheets";
import type { Saved } from "./write";

const CHECKS = "owl_trade_checks";
const LEVELS = "owl_trade_check_levels";

// The sheet's sentence for the row, as it wrote it.
export type Said = { text: string; level: "problem" | "note" | "plain" };

export type Done =
  // Saved; `unchecked` when the sheet's check of it could not be read.
  | { state: "saved"; id: string; said?: Said; unchecked?: true }
  // Not saved, or not known to be: `id` goes back with the retry.
  | {
      state: "again";
      why: Exclude<Saved["state"], "saved" | "found" | "full" | "other">;
      id?: string;
    }
  // No row could be found for it, nothing written.
  | { state: "notPlaced" }
  | Extract<Saved, { state: "other" }>;

type Writer = {
  save: (row: readonly Value[], earlier?: string) => Promise<Saved>;
};
type Sheet = { read: (names: readonly string[]) => Promise<Read> };

// The check of the block's row `index`: nothing when the row has none, or the
// sheet has no check's name; `unread` when the read failed.
async function checkOf(
  sheet: Sheet,
  index: number,
): Promise<Said | "unread" | undefined> {
  const read = await sheet.read([CHECKS, LEVELS]);
  if (read.state !== "read") return "unread";
  const { [CHECKS]: checks, [LEVELS]: levels } = read.values;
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
  if (saved.state !== "saved" && saved.state !== "found") {
    // #183 is to grow a full block and save on; until it does, a full block is
    // a trade the sheet could not be extended for, kept in the form.
    if (saved.state === "full") return { state: "notPlaced" };
    if (saved.state === "other") return saved;
    // Nothing known saved: the form keeps every field, and a retry passes the
    // ID back, so an update that landed unseen is found, never written twice.
    const id = "id" in saved ? saved.id : undefined;
    return { state: "again", why: saved.state, ...(id && { id }) };
  }
  // Read once, after the write's read-back. Measured in #4: a written row's
  // dependent values were worked out within a second; whether the check is
  // ready by this read is the phone check's to show.
  const said = await checkOf(sheet, saved.index);
  if (said === "unread")
    return { state: "saved", id: saved.id, unchecked: true };
  return { state: "saved", id: saved.id, ...(said && { said }) };
}
