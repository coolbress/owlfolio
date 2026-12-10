// The add-a-trade form's input, kept on this phone while the app leaves to sign
// in again (#177, from #163). Decided 2026-12-11: kept until a signed-in
// opening on the same sheet puts it back in the form, or until sign-out.
import type { Draft } from "./trade";

const KEY = "owlfolio.draft";

export type FormKept = {
  draft: Draft;
  dateTouched: boolean;
  // The ID a troubled save gave: the retry still looks for it first.
  earlier?: string | undefined;
};

// The sheet the kept input is for, and the input; storage blocked or
// holding something else reads as nothing kept.
function read(): { sheet?: unknown; form?: FormKept } {
  try {
    return JSON.parse(localStorage.getItem(KEY) ?? "{}") ?? {};
  } catch {
    return {};
  }
}

// False when it could not be kept: leaving would then lose it.
export function keepDraft(sheet: string, form: FormKept): boolean {
  try {
    localStorage.setItem(KEY, JSON.stringify({ sheet, form }));
    return true;
  } catch {
    return false;
  }
}

// Whether input is kept, for `sheet` when one is named.
export const hasDraft = (sheet?: string): boolean =>
  read().form !== undefined && (sheet === undefined || read().sheet === sheet);

// The input kept for this sheet, given out once. Another sheet's stays.
export function takeDraft(sheet: string): FormKept | undefined {
  if (!hasDraft(sheet)) return undefined;
  const { form } = read();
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
