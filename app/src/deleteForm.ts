// Deleting from the edit form (#180), with no screen: the question, the press
// that answers it, and what the answer of `deleteTrade` does to the form.
import type { DeleteDone, Deletion } from "./deleteTrade";
import { answeredEdit, type Editing, startEdit } from "./editForm";
import type { Draft } from "./trade";

// Decided 2026-12-13: no read-only trade is deleted here, whatever the reason.
export const mayDelete = (now: Editing) =>
  !now.saving.busy &&
  "draft" in now.opened &&
  now.deleting?.done?.state !== "deleted";

export const askDelete = (now: Editing): Editing =>
  mayDelete(now) ? { ...now, deleting: { asking: true } } : now;

export const cancelDelete = ({ deleting: _, ...now }: Editing): Editing => now;

// "Delete" in the question: the trade to delete, as the sheet's values were
// when it opened. The form waits as it does for a save.
export function pressDelete(now: Editing): Editing & { remove?: Deletion } {
  const { id, cells: shown } = now.opened;
  if (!now.deleting?.asking || !mayDelete(now) || !id) return now;
  return {
    ...cancelDelete(now),
    saving: { busy: true },
    remove: { id, shown, ...(now.maybeDeleted && { sent: true }) },
  };
}

// The form is kept over a sign-in, with nothing typed too: the delete waits for
// one, or may have landed, which its retry has to know.
export const holdsDelete = ({ deleting, maybeDeleted }: Editing): boolean =>
  maybeDeleted === true ||
  (deleting?.done?.state === "again" && deleting.done.why === "signedOut");

// The answer to a delete. Changed in the sheet, the form goes on from the row
// as it is now, as after a save; a refusal leaves every field as typed.
export function answeredDelete(now: Editing, done: DeleteDone): Editing {
  const { maybeDeleted: _, ...rest } = cancelDelete(now);
  const free = { ...rest, saving: { busy: false } };
  switch (done.state) {
    case "deleted":
      return { ...startEdit(now.opened), deleting: { done } };
    case "changed": {
      const { yours = {}, ...after } = answeredEdit(now, done);
      // What the sheet holds by now, as after a save of theirs that landed
      // unseen, is nothing to keep aside.
      const other = Object.entries(yours).filter(
        ([key, value]) => after.form.draft[key as keyof Draft] !== value,
      );
      return {
        ...after,
        saving: { busy: false },
        deleting: { done },
        ...(other.length > 0 && { yours: Object.fromEntries(other) }),
      };
    }
    case "again":
      return {
        ...free,
        // Another write of this app still runs. Decided 2026-12-13: the
        // question stays, so nothing looks deleted.
        deleting: done.why === "saving" ? { asking: true } : { done },
        ...(done.sent && { maybeDeleted: true as const }),
      };
    default:
      return { ...free, deleting: { done } };
  }
}
