// The save step of the edit form (#179), with no screen: the row goes to
// write.ts' `edit`, which changes it only while it is still what the form
// opened with; then the sheet's check of it is read, as for a new trade.
import { type Opened, openRow } from "./editTrade";
import { checked, type Done, type Sheet, same, type Writer } from "./saveTrade";
import type { Value } from "./sheets";
import type { Edited } from "./write";

export type Edit = {
  id: string;
  // The twelve cells the form opened with, and as they are to be.
  shown: readonly Value[];
  next: readonly Value[];
  // What earlier saves of this form sent that may have landed unseen.
  tried: readonly (readonly Value[])[];
};

export type EditDone =
  // Saved: `cells` are the row as the sheet has it now.
  | (Extract<Done, { state: "saved" }> & { cells: Value[] })
  // The row is no longer what the form opened with, or a formula is in the
  // way: nothing written. `first` when an earlier save of this form landed
  // unseen, so its values are in the sheet.
  | { state: "changed"; now: Opened; first?: true }
  | (Extract<Edited, { state: "formula" }> & { first?: true })
  | Extract<
      Edited,
      { state: "gone" | "shared" | "outside" | "moved" | "other" }
    >
  // Not saved, or not known to be: `sent` is what may have landed.
  | {
      state: "again";
      why: Extract<Done, { state: "again" }>["why"];
      sent?: readonly Value[];
    };

export async function saveEdit(
  writer: Pick<Writer, "edit">,
  sheet: Sheet,
  { id, shown, next, tried }: Edit,
): Promise<EditDone> {
  const saved = async (index: number, cells: Value[]): Promise<EditDone> => ({
    ...(await checked(sheet, id, index)),
    cells,
  });
  let done = await writer.edit(id, shown, next);
  let first = false;
  const [row, another] = done.state === "changed" ? done.rows : [];
  if (row && !another) {
    // After a save that may have landed, only the cells sent are compared: a
    // formula left in place may have followed them.
    const landed =
      tried.length === 0
        ? same(row.cells, next)
        : next.every(
            (cell, c) =>
              [next, ...tried].every((sent) => sent[c] === shown[c]) ||
              row.cells[c] === cell,
          );
    if (landed) return saved(row.index, row.cells);
    // An earlier save landed, and the form was edited since: that row is
    // changed, unless another of its cells differs too.
    first = tried.some((sent) => {
      const at = sent.flatMap((cell, c) => (cell === shown[c] ? [] : [c]));
      return at.length > 0 && at.every((c) => row.cells[c] === sent[c]);
    });
    if (tried.some((sent) => same(row.cells, sent))) {
      done = await writer.edit(id, row.cells, next);
    }
  }
  switch (done.state) {
    case "edited":
      // Read back otherwise: what the row holds is not known.
      return done.differs.length === 0
        ? saved(done.index, done.row)
        : { state: "again", why: "failed", sent: next };
    case "changed": {
      const [now, other] = done.rows;
      return {
        state: "changed",
        now: openRow(now?.cells ?? [], other && "shared"),
        ...(first && { first }),
      };
    }
    case "formula":
      return { ...done, ...(first && { first }) };
    case "gone":
    case "shared":
    case "outside":
    case "moved":
    case "other":
      return done;
    default:
      return {
        state: "again",
        why: done.state,
        ...("written" in done && { sent: next }),
      };
  }
}
