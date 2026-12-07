import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { chooseLanguage, pickLanguage, showLanguage } from "./language";
import { words } from "./words";

let page: { title: string; documentElement: { lang: string } };

function phone(...languages: string[]) {
  vi.stubGlobal("navigator", { languages });
}

beforeEach(() => {
  const stored = new Map<string, string>();
  vi.stubGlobal("localStorage", {
    getItem: (key: string) => stored.get(key) ?? null,
    setItem: (key: string, value: string) => stored.set(key, value),
    removeItem: (key: string) => stored.delete(key),
  });
  page = { title: "", documentElement: { lang: "" } };
  vi.stubGlobal("document", page);
});
afterEach(() => vi.unstubAllGlobals());

test("both languages' tables have the same keys", () => {
  expect(Object.keys(words.ko).sort()).toEqual(Object.keys(words.en).sort());
});

test.each([
  [["ko-KR", "en-US"], null, "ko"],
  [["de-DE", "en-GB"], null, "en"],
  // The device's order decides, not the app's.
  [["en-US", "ko-KR"], null, "en"],
  [["de-DE"], null, "en"],
  [["en-US"], "ko", "ko"],
  // Not a language the app has, so as if nothing were stored.
  [["ko-KR"], "fr", "ko"],
])("a device with %j and %j stored shows %s", (device, stored, shown) => {
  expect(pickLanguage(device, stored)).toBe(shown);
});

test("the page's lang and title follow the language shown", () => {
  phone("ko-KR");
  expect(showLanguage()).toBe("ko");
  expect(page).toEqual({
    title: words.ko.name,
    documentElement: { lang: "ko" },
  });
});

test("a chosen language is kept, and wins over the device", () => {
  phone("en-US");
  expect(chooseLanguage("ko")).toBe("ko");
  expect(page.documentElement.lang).toBe("ko");
  expect(showLanguage()).toBe("ko");
});

test("choosing to follow the device forgets the stored language", () => {
  phone("en-US");
  chooseLanguage("ko");
  expect(chooseLanguage(null)).toBe("en");
  expect(showLanguage()).toBe("en");
});

test("a phone that refuses storage still shows a page", () => {
  const refuse = () => {
    throw new Error("SecurityError");
  };
  vi.stubGlobal("localStorage", {
    getItem: refuse,
    setItem: refuse,
    removeItem: refuse,
  });
  phone("ko-KR");
  expect(showLanguage()).toBe("ko");
  expect(chooseLanguage("en")).toBe("en");
  expect(page.documentElement.lang).toBe("en");
});
