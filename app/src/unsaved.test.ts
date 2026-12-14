import { expect, test, vi } from "vitest";
import { forgetUnsaved, openUnsaved } from "./unsaved";

// A phone's storage, kept between openings of the app.
const phone = () => {
  const items = new Map<string, string>();
  return {
    getItem: (key: string) => items.get(key) ?? null,
    setItem: (key: string, value: string) => {
      items.set(key, value);
    },
  };
};

const cells = [46037, null, null, null, "매수", "005930", "KRW", 2.5];

test("an unconfirmed trade survives closing and reopening the app", () => {
  const storage = phone();
  const first = openUnsaved(() => storage);
  const key = first.keep("sheet-a", cells);
  first.mark(key, "tKEPT0001");
  // The app closes; the next opening reads the same storage.
  const next = openUnsaved(() => storage);
  expect(next.list("sheet-a")).toEqual([
    { key, sheet: "sheet-a", cells, id: "tKEPT0001" },
  ]);
  // Another sheet's trades are not this sheet's.
  expect(next.list("sheet-b")).toEqual([]);
});

test("after sign-out a list opened before it writes nothing, and a new one is empty (#459)", () => {
  const items = new Map<string, string>();
  vi.stubGlobal("localStorage", {
    removeItem: (key: string) => items.delete(key),
  });
  const storage = {
    getItem: (key: string) => items.get(key) ?? null,
    setItem: (key: string, value: string) => {
      items.set(key, value);
    },
  };
  const old = openUnsaved(() => storage);
  const one = old.keep("sheet-a", cells);
  old.keep("sheet-a", cells);
  expect(items.has("owlfolio.unsaved")).toBe(true);
  forgetUnsaved();
  expect(items.has("owlfolio.unsaved")).toBe(false);
  // A check or an "add it again" still under way from before the sign-out.
  old.forget(one);
  old.mark(old.keep("sheet-a", cells), "tLATE0001");
  expect(items.has("owlfolio.unsaved")).toBe(false);
  expect(openUnsaved(() => storage).list("sheet-a")).toEqual([]);
  vi.unstubAllGlobals();
});

test("a confirmed trade is forgotten, the others kept", () => {
  const storage = phone();
  const unsaved = openUnsaved(() => storage);
  const one = unsaved.keep("sheet-a", cells);
  const two = unsaved.keep("sheet-a", cells);
  expect(one).not.toBe(two);
  unsaved.forget(one);
  expect(openUnsaved(() => storage).list("sheet-a")).toMatchObject([
    { key: two },
  ]);
});

test("with storage blocked the trade is kept for this opening", () => {
  const blocked = () => {
    throw new Error("blocked");
  };
  const unsaved = openUnsaved(() => ({ getItem: blocked, setItem: blocked }));
  const key = unsaved.keep("sheet-a", cells);
  expect(unsaved.list("sheet-a")).toMatchObject([{ key }]);
});

test("storage holding something else is read as no trades", () => {
  const storage = phone();
  storage.setItem("owlfolio.unsaved", "{not json");
  expect(openUnsaved(() => storage).list("sheet-a")).toEqual([]);
  storage.setItem("owlfolio.unsaved", '{"a":1}');
  expect(openUnsaved(() => storage).list("sheet-a")).toEqual([]);
  // Items not of a kept trade's shape are dropped, the others kept.
  const good = { key: "k", sheet: "sheet-a", cells: [1] };
  storage.setItem(
    "owlfolio.unsaved",
    JSON.stringify([null, 1, { key: "k" }, { ...good, id: 7 }, good]),
  );
  const unsaved = openUnsaved(() => storage);
  expect(unsaved.list("sheet-a")).toEqual([good]);
  unsaved.forget("k");
  expect(unsaved.list("sheet-a")).toEqual([]);
});
