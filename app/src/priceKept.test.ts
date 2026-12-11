import { afterEach, expect, test, vi } from "vitest";
import { dropPrice, keepPrice, takePrice } from "./priceKept";

afterEach(() => vi.unstubAllGlobals());

test("a typed price is kept as typed and given to its sheet once", () => {
  const into = new Map<string, string>();
  vi.stubGlobal("localStorage", {
    getItem: (key: string) => into.get(key) ?? null,
    setItem: (key: string, value: string) => into.set(key, value),
    removeItem: (key: string) => into.delete(key),
  });
  const typed = { code: "005930", text: "1,500" };
  expect(keepPrice("sheet-1", typed)).toBe(true);
  expect(takePrice("sheet-2")).toBeUndefined();
  expect(takePrice("sheet-1")).toEqual(typed);
  expect(takePrice("sheet-1")).toBeUndefined();
  keepPrice("sheet-1", typed);
  dropPrice();
  expect(takePrice("sheet-1")).toBeUndefined();
});
