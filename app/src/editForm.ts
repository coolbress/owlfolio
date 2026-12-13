// The edit form's state (#179), with no screen: the add form's, opened with a
// trade, and what the answer of `saveEdit` does to it.
import type { DeleteDone } from "./deleteTrade";
import type { FormKept } from "./draftKept";
import {
  editedRow,
  editStops,
  FIELD_COL,
  type Opened,
  openRow,
} from "./editTrade";
import type { Edit, EditDone } from "./saveEdit";
import { changedIn } from "./saveForm";
import type { Value } from "./sheets";
import {
  type Draft,
  emptyDraft,
  type Field,
  type Offered,
  shownFields,
  takenAway,
} from "./trade";
import { type FormState, leave } from "./tradeForm";

export type Editing = {
  // The row as the form opened with it, or read-only since the sheet changed.
  opened: Opened;
  form: FormState;
  // A save under way, and the last one's answer until the next press.
  saving: { busy: boolean; done?: EditDone };
  // What saves that ended in trouble sent: the sheet may hold it.
  tried: readonly (readonly Value[])[];
  // The person's changes a row changed in the sheet took out of the form, a
  // split's shares with their sign, until a save lands.
  yours?: Partial<Draft>;
  // The delete (#180, deleteForm.ts): its question is open, or the last one's
  // answer, until the next press of either button.
  deleting?: { asking?: true; done?: DeleteDone };
  // A delete that ended in trouble may have landed unseen.
  maybeDeleted?: true;
};

// What a refused or failed press, and a sign-in, leave as it was.
const aside = ({
  yours,
  maybeDeleted,
}: Pick<Editing, "yours" | "maybeDeleted">) => ({
  ...(yours && { yours }),
  ...(maybeDeleted && { maybeDeleted }),
});

export const startEdit = (opened: Opened): Editing => ({
  opened,
  form: {
    // A read-only trade shows no form.
    draft: "draft" in opened ? opened.draft : emptyDraft(),
    notes: {},
    dateTouched: true,
  },
  saving: { busy: false },
  tried: [],
});

// The form as it is kept over a sign-in, and back from it.
export const keptEdit = ({
  opened,
  form,
  tried,
  ...now
}: Editing): FormKept => ({
  draft: form.draft,
  dateTouched: true,
  edit: { cells: opened.cells, tried, ...aside(now) },
});

export const fromKept = (
  draft: Draft,
  { cells, ...rest }: NonNullable<FormKept["edit"]>,
): Editing => {
  const start = startEdit(openRow(cells));
  return { ...start, form: { ...start.form, draft }, ...rest };
};

const changes = ({ opened, form }: Editing) =>
  "draft" in opened ? changedIn(form.draft, opened.draft) : [];

export const isEdited = (now: Editing) => changes(now).length > 0;

// Decided 2026-12-13: nothing changed, nothing to save. A change that may
// have landed can still be taken back.
export const maySave = (now: Editing) =>
  !now.saving.busy &&
  "draft" in now.opened &&
  (isEdited(now) || now.tried.length > 0);

// What a leave would lose; while a save runs, nothing is asked.
export const isUnsaved = (now: Editing) =>
  maySave(now) ||
  (!now.saving.busy && "draft" in now.opened && now.yours !== undefined);

// Pressing save: the edit to send, or every part that stops it told as if it
// had been left.
export function pressEdit(
  now: Editing,
  kinds: readonly Offered[],
): Editing & { send?: Edit } {
  const { opened, form, saving, tried } = now;
  // Built anew: an edit given with the last press is never given again.
  const kept = { opened, form, saving, tried, ...aside(now) };
  if (!maySave(now) || !opened.id) return kept;
  const { id, cells: shown } = opened;
  const stops = editStops(shown, form.draft, kinds);
  if (stops.length > 0) {
    const told = stops.reduce(leave, form);
    return { ...kept, form: told, saving: { busy: false } };
  }
  const next = editedRow(shown, form.draft, kinds);
  return { ...kept, saving: { busy: true }, send: { id, shown, next, tried } };
}

// The person's changes as the row would have held them, `sheet` the row as it
// is now. A field the type does not show is no change of theirs. One typed back
// to what the form opened with is, while the sheet holds what a save in
// trouble sent.
function yoursOf(now: Editing, sheet: Opened): Partial<Draft> {
  const { draft } = now.form;
  const taken = now.tried.flatMap((sent) => {
    const was = openRow(sent);
    return "draft" in was ? changedIn(draft, was.draft) : [];
  });
  const back = changedIn(draft, startEdit(sheet).form.draft).filter((key) =>
    taken.includes(key),
  );
  const hidden = (key: string) =>
    key in FIELD_COL &&
    !(draft.kind && shownFields(draft.kind).includes(key as Field));
  const keys = [...changes(now), ...back]
    .map((key) => (key === "reverse" ? "quantity" : key))
    .filter((key) => !hidden(key));
  const yours = Object.fromEntries(keys.map((key) => [key, draft[key]]));
  if ("quantity" in yours && takenAway(draft, "quantity")) {
    yours.quantity = `-${draft.quantity.trim().replace(/^-/, "")}`;
  }
  return yours;
}

// The answer to a save. Saved, or changed in the sheet, the form goes on from
// the row as the sheet has it; anything else leaves every field as typed.
export function answeredEdit(now: Editing, done: EditDone): Editing {
  const { opened, form, tried, yours } = now;
  const kept = { opened, form, tried, ...aside(now) };
  switch (done.state) {
    case "saved":
      return {
        ...startEdit(openRow(done.cells)),
        saving: { busy: false, done },
      };
    case "changed": {
      const all = { ...yours, ...yoursOf(now, done.now) };
      return {
        ...startEdit(done.now),
        saving: { busy: false, done },
        ...(Object.keys(all).length > 0 && { yours: all }),
      };
    }
    default: {
      // Another save of this writer still runs: nothing is said.
      const quiet = done.state === "again" && done.why === "saving";
      const saving = { busy: false, ...(!quiet && { done }) };
      const sent = "sent" in done && done.sent;
      return { ...kept, saving, tried: sent ? [...tried, sent] : tried };
    }
  }
}
