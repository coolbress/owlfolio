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

test("a kept price is given back within an hour, and dropped after it (#381)", () => {
  const into = new Map<string, string>();
  vi.stubGlobal("localStorage", {
    getItem: (key: string) => into.get(key) ?? null,
    setItem: (key: string, value: string) => into.set(key, value),
    removeItem: (key: string) => into.delete(key),
  });
  vi.useFakeTimers({ now: 1_000_000_000 });
  const typed = { code: "005930", text: "1,500" };
  keepPrice("sheet-1", typed);
  vi.advanceTimersByTime(60 * 60 * 1000);
  expect(takePrice("sheet-1")).toEqual(typed);
  keepPrice("sheet-1", typed);
  vi.advanceTimersByTime(60 * 60 * 1000 + 1);
  expect(takePrice("sheet-1")).toBeUndefined();
  expect(into.size).toBe(0);
  vi.useRealTimers();
});
