import { expect, test } from "vitest";
import type { Values } from "./homeFigures";
import { FORM_NAMES, readLists } from "./tradeLists";

// The sheet's fifteen words: nine the app knows, six it does not offer.
const EN =
  "Deposit|Withdrawal|Buy|Sell|Dividend|Interest|Buy currency|Sell currency|Split|Fee|Transfer|Return of capital|Merger|Spin-off|Demerger".split(
    "|",
  );
const rows = (...cells: (string | number | null)[]) =>
  cells.map((cell) => [cell]);

const values = (extra: Values = {}): Values => ({
  owl_kinds: rows(...EN),
  owl_accounts: rows("Brokerage", "Pension", null, "Brokerage", " Cash "),
  owl_currency_list: rows("krw", "USD", null),
  ...extra,
});

test("the form reads the types, accounts and currencies by their names", () => {
  expect(FORM_NAMES).toEqual([
    "owl_kinds",
    "owl_accounts",
    "owl_currency_list",
  ]);
  const lists = readLists(values());
  expect(lists?.kinds.map((kind) => kind.kind)).toHaveLength(9);
  expect(lists?.accounts).toEqual(["Brokerage", "Pension", "Cash"]);
  // Written in capitals, as the row will hold them.
  expect(lists?.currencies).toEqual(["KRW", "USD"]);
});

test("no type the app knows means no form", () => {
  expect(readLists(values({ owl_kinds: "missing" }))).toBeUndefined();
  expect(readLists(values({ owl_kinds: [] }))).toBeUndefined();
  expect(readLists(values({ owl_kinds: rows(null, "Fee") }))).toBeUndefined();
  const { owl_kinds: _, ...without } = values();
  expect(readLists(without)).toBeUndefined();
});

test("a missing or empty account or currency list leaves the form", () => {
  for (const name of ["owl_accounts", "owl_currency_list"]) {
    for (const gone of ["missing" as const, [], rows(null, " ")]) {
      const lists = readLists(values({ [name]: gone }));
      expect(lists?.kinds).toHaveLength(9);
      expect(
        lists?.[name === "owl_accounts" ? "accounts" : "currencies"],
      ).toEqual([]);
    }
  }
});
