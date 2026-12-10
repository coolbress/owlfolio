import { afterEach, expect, test, vi } from "vitest";
import { dropDraft, isKept, keepDraft, takeDraft } from "./draftKept";
import { emptyDraft } from "./trade";

afterEach(() => vi.unstubAllGlobals());

test("only the input kept as it stands counts as kept; it is given to its sheet once", () => {
  const into = new Map<string, string>();
  vi.stubGlobal("localStorage", {
    getItem: (key: string) => into.get(key) ?? null,
    setItem: (key: string, value: string) => into.set(key, value),
    removeItem: (key: string) => into.delete(key),
  });
  const form = {
    draft: { ...emptyDraft(46000), code: "005930" },
    dateTouched: false,
  };
  expect(isKept(form)).toBe(false);
  keepDraft("sheet-1", form);
  expect(isKept(form)).toBe(true);
  // Typed on after it was kept: leaving would lose that, so it is asked.
  expect(isKept({ ...form, draft: { ...form.draft, note: "more" } })).toBe(
    false,
  );
  expect(takeDraft("sheet-2")).toBeUndefined();
  expect(takeDraft("sheet-1")).toEqual(form);
  expect(takeDraft("sheet-1")).toBeUndefined();
  keepDraft("sheet-1", form);
  dropDraft();
  expect(isKept(form)).toBe(false);
});
