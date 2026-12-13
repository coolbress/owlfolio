// The add-a-trade form's save (#177), with no screen: what pressing save does to
// the form, and what the answer of `saveTrade` does to it. Only `send` calls
// the save step it is given.
import { type Done, spoken } from "./saveTrade";
import type { Value } from "./sheets";
import {
  canSave,
  type Draft,
  emptyDraft,
  type Offered,
  tradeRow,
} from "./trade";
import { type FormState, leave, startForm } from "./tradeForm";

export type Saving = {
  // A save is under way: pressing again sends nothing.
  busy: boolean;
  // The last save's answer, until the next press.
  done?: Done;
  // The ID a troubled save may have sent: the retry gives it back, so a write
  // that landed unseen is found, never written twice.
  earlier?: string;
};

export type Saver = {
  form: FormState;
  saving: Saving;
  // The fields of a saved trade the sheet spoke of, as they were saved.
  asSaved?: Draft;
};

export const idle: Saving = { busy: false };

// Pressing save: the row to send, or, when the form may not be saved, every
// part that stops it told as if it had been left.
export function press(
  now: Saver,
  kinds: readonly Offered[],
): Saver & { row?: Value[] } {
  const { form, saving, asSaved } = now;
  const held = asSaved && { asSaved };
  if (saving.busy) return { form, saving, ...held };
  const { done: _, ...rest } = saving;
  const { ok, stops } = canSave(form.draft, kinds);
  if (!ok) return { form: stops.reduce(leave, form), saving: rest, ...held };
  return {
    form,
    ...held,
    saving: { ...rest, busy: true },
    row: tradeRow(form.draft, kinds),
  };
}

// The pressed row to the save step, with the ID a troubled save gave. A step
// that throws answers as a failed save: the button is freed and says so.
export async function send(
  save: (row: readonly Value[], earlier?: string) => Promise<Done>,
  row: readonly Value[],
  earlier: string | undefined,
): Promise<Done> {
  try {
    return await save(row, earlier);
  } catch {
    return { state: "again", why: "failed" };
  }
}

// A change the person makes to the form. None while a save runs: its answer
// may empty the form, and an edit made meanwhile would be lost unsaid.
export const typed = <T extends { form: FormState; saving: { busy: boolean } }>(
  now: T,
  change: (form: FormState) => FormState,
): T => (now.saving.busy ? now : { ...now, form: change(now.form) });

// What differs between two inputs. An empty field, an unset choice and a
// switch turned off are all nothing.
export const changedIn = (draft: Draft, from: Draft) =>
  [...new Set([...Object.keys(draft), ...Object.keys(from)])]
    .map((key) => key as keyof Draft)
    .filter((key) => (draft[key] || undefined) !== (from[key] || undefined));

// The answer to a save. A saved trade empties the form, its date kept, for
// the next one; anything else leaves every field as typed. So does a saved
// trade the sheet has a sentence about (#177): the person may fix it at once,
// and the next save carries its ID, so that row is changed, not added again.
export function answered(now: Saver, done: Done): Saver {
  // Until a save answers saved, the sheet still holds what it held.
  const held = now.asSaved && { asSaved: now.asSaved };
  // Another save of this writer still runs, perhaps from a form left before
  // its answer: nothing is said, and the button can be pressed again.
  if (done.state === "again" && done.why === "saving") {
    return { form: now.form, saving: { ...now.saving, busy: false }, ...held };
  }
  if (spoken(done)) {
    return {
      form: now.form,
      saving: { busy: false, done, earlier: done.id },
      asSaved: now.form.draft,
    };
  }
  if (done.state === "saved") {
    const { date } = now.form.draft;
    const form = { ...startForm(date), dateTouched: now.form.dateTouched };
    return { form, saving: { busy: false, done } };
  }
  const earlier = (done.state === "again" && done.id) || now.saving.earlier;
  return {
    form: now.form,
    saving: { busy: false, done, ...(earlier && { earlier }) },
    ...held,
  };
}

// Leaving the form would lose what was typed (#177), so it asks first. Not
// while a save runs, whose answer decides what stays; not for a date alone;
// after the sheet spoke of the saved trade, only for an edit since.
export function unsaved({ form, saving, asSaved }: Saver): boolean {
  if (saving.busy) return false;
  const { draft } = form;
  return changedIn(draft, asSaved ?? emptyDraft(draft.date)).length > 0;
}
