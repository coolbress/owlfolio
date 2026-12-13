// The add-a-trade or the edit form's input, kept on this phone while the app leaves to sign
// in again (#177, from #163). Decided 2026-12-11: kept until a signed-in
// opening on the same sheet puts it back in the form, or until sign-out; and
// for one hour at most (#381, keptAge.ts).
import { keptAt, stillKept } from "./keptAge";
import type { Value } from "./sheets";
import type { Draft } from "./trade";

const KEY = "owlfolio.draft";

export type FormKept = {
  draft: Draft;
  dateTouched: boolean;
  // The ID a troubled save gave: the retry still looks for it first.
  earlier?: string | undefined;
  // The edit form's input (#179): the row as it opened, so a save after the
  // sign-in is still compared with that, what may have landed, and the
  // person's changes kept aside.
  edit?: {
    cells: Value[];
    tried: readonly (readonly Value[])[];
    yours?: Partial<Draft>;
    // A delete that may have landed unseen (#180).
    maybeDeleted?: true;
  };
};

// The sheet the kept input is for, and the input; storage blocked, holding
// something else, or kept over an hour ago reads as nothing kept.
function read(): { sheet?: unknown; form?: FormKept } {
  try {
    const kept = JSON.parse(localStorage.getItem(KEY) ?? "{}") ?? {};
    return stillKept(kept.at) ? kept : {};
  } catch {
    return {};
  }
}

// False when it could not be kept: leaving would then lose it.
export function keepDraft(sheet: string, form: FormKept): boolean {
  try {
    localStorage.setItem(KEY, JSON.stringify({ sheet, form, at: keptAt() }));
    return true;
  } catch {
    return false;
  }
}

// Whether the kept input is this form's as it stands: leaving loses nothing.
export const isKept = (form: FormKept): boolean =>
  JSON.stringify(read().form?.draft) === JSON.stringify(form.draft);

// The input kept for this sheet, given out once. Another sheet's stays, while
// it is within the hour; older input is dropped.
export function takeDraft(sheet: string): FormKept | undefined {
  const { sheet: kept, form } = read();
  if (kept === undefined) dropDraft();
  if (kept !== sheet) return undefined;
  dropDraft();
  return form;
}

export function dropDraft(): void {
  try {
    localStorage.removeItem(KEY);
  } catch {
    // Blocked: nothing was kept.
  }
}
