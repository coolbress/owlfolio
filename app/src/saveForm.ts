// The add-a-trade form's save (#177), with no screen: what pressing save does to
// the form, and what the answer of `saveTrade` does to it. Nothing here sends.
import { type Done, spoken } from "./saveTrade";
import type { Value } from "./sheets";
import { canSave, type Offered, tradeRow } from "./trade";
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

export type Saver = { form: FormState; saving: Saving };

export const idle: Saving = { busy: false };

// Pressing save: the row to send, or, when the form may not be saved, every
// part that stops it told as if it had been left.
export function press(
  { form, saving }: Saver,
  kinds: readonly Offered[],
): Saver & { row?: Value[] } {
  if (saving.busy) return { form, saving };
  const { done: _, ...rest } = saving;
  const { ok, stops } = canSave(form.draft, kinds);
  if (!ok) return { form: stops.reduce(leave, form), saving: rest };
  return {
    form,
    saving: { ...rest, busy: true },
    row: tradeRow(form.draft, kinds),
  };
}

// A change the person makes to the form. None while a save runs: its answer
// may empty the form, and an edit made meanwhile would be lost unsaid.
export const typed = (
  now: Saver,
  change: (form: FormState) => FormState,
): Saver => (now.saving.busy ? now : { ...now, form: change(now.form) });

// The answer to a save. A saved trade empties the form, its date kept, for
// the next one; anything else leaves every field as typed. So does a saved
// trade the sheet has a sentence about (#177): the person may fix it at once,
// and the next save carries its ID, so that row is changed, not added again.
export function answered(now: Saver, done: Done): Saver {
  // Another save of this writer still runs, perhaps from a form left before
  // its answer: nothing is said, and the button can be pressed again.
  if (done.state === "again" && done.why === "saving") {
    return { form: now.form, saving: { ...now.saving, busy: false } };
  }
  if (spoken(done)) {
    return { form: now.form, saving: { busy: false, done, earlier: done.id } };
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
  };
}
