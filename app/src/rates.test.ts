import { expect, test } from "vitest";
import contract from "../contract.json" with { type: "json" };
import type { Values } from "./homeFigures";
import { RATE_NAMES, ratesToSave } from "./rates";
import type { Value } from "./sheets";

const DAY = 46000;

// `owl_currencies` rows (code first), `owl_currency_live` beside them, and
// what the sheet holds of the saved rates: a rate and a code per row, and a
// day per row.
const sheet = (
  codes: string[],
  live: Value[],
  saved: Value[][] = [],
  days: Value[] | "missing" = [],
  extra: Values = {},
): Values => ({
  owl_base_currency: [["KRW"]],
  owl_currencies: codes.map((code) => [code, 0, 0, 0, 1]),
  owl_currency_live: live.map((rate) => [rate]),
  owl_saved_rates: saved,
  owl_saved_rate_dates: days === "missing" ? "missing" : days.map((d) => [d]),
  ...extra,
});

test("each foreign currency with a live rate above 0 is written with its code; the rest are left", () => {
  // USD and JPY have a live rate, EUR has none.
  const values = sheet(["KRW", "USD", "EUR", "JPY"], [null, 1380.5, null, 9.1]);
  expect(ratesToSave(values, DAY)).toEqual([
    { index: 1, rate: 1380.5, code: "USD" },
    { index: 3, rate: 9.1, code: "JPY" },
  ]);
});

test("the base's own row, and a rate that is empty, zero, negative, text or not finite, are never written", () => {
  const values = sheet(
    ["KRW", "USD", "EUR", "JPY", "GBP", "CNY"],
    [1, 0, -2, "1.2", Number.NaN, 190],
  );
  expect(ratesToSave(values, DAY)).toEqual([
    { index: 5, rate: 190, code: "CNY" },
  ]);
});

test("rates already saved with the same code and the day are not written again", () => {
  const values = sheet(
    ["KRW", "USD", "JPY"],
    [null, 1380, 9],
    [[], [1380, "USD"], [9, "JPY"]],
    [null, DAY, DAY],
  );
  expect(ratesToSave(values, DAY)).toEqual([]);
  // The next day, or another rate, or another code in the row, writes it.
  expect(ratesToSave(values, DAY + 1)).toHaveLength(2);
  const moved = sheet(
    ["KRW", "USD", "JPY"],
    [null, 1381, 9],
    [[], [1380, "USD"], [9, "EUR"]],
    [null, DAY, DAY],
  );
  expect(ratesToSave(moved, DAY).map(({ index }) => index)).toEqual([1, 2]);
});

test("with the day not known, only a rate or code the sheet lacks, or a row with no day saved, is certain to need writing", () => {
  const saved = [[], [1380, "USD"], [9, "JPY"]];
  const codes = ["KRW", "USD", "JPY"];
  const live = [null, 1380, 9];
  // Both saved with a day, whichever: nothing is certain to be written.
  expect(
    ratesToSave(sheet(codes, live, saved, [null, 1, 2]), undefined),
  ).toEqual([]);
  // A rate that moved, a code that moved, a row with no day or a day that is
  // not a day above 0: certain.
  const moved = ratesToSave(
    sheet(codes, [null, 1381, 9], saved, [null, 1, 2]),
    undefined,
  );
  expect(moved.map(({ index }) => index)).toEqual([1]);
  const undated = ratesToSave(
    sheet(codes, live, saved, [null, null, 0]),
    undefined,
  );
  expect(undated.map(({ index }) => index)).toEqual([1, 2]);
  // A sheet without the day's name: rate and code alone, as with a day.
  expect(ratesToSave(sheet(codes, live, saved, "missing"), undefined)).toEqual(
    [],
  );
});

test("a sheet without the date's name is judged by rate and code alone", () => {
  const values = sheet(
    ["KRW", "USD"],
    [null, 1380],
    [[], [1380, "USD"]],
    "missing",
  );
  expect(ratesToSave(values, DAY)).toEqual([]);
  expect(
    ratesToSave(
      sheet(["KRW", "USD"], [null, 1381], [[], [1380, "USD"]], "missing"),
      DAY,
    ),
  ).toEqual([{ index: 1, rate: 1381, code: "USD" }]);
});

test("the switch off writes nothing; on, or no switch name, writes", () => {
  const rows = ["KRW", "USD"];
  const live = [null, 1380];
  const write = [{ index: 1, rate: 1380, code: "USD" }];
  const with_ = (switchValue: Values[string] | undefined) =>
    ratesToSave(
      sheet(
        rows,
        live,
        [],
        [],
        switchValue === undefined ? {} : { owl_save_rates: switchValue },
      ),
      DAY,
    );
  expect(with_([[false]])).toEqual([]);
  expect(with_([[true]])).toEqual(write);
  expect(with_(undefined)).toEqual(write);
  expect(with_("missing")).toEqual(write);
});

test("a name the sheet lacks leaves nothing to write", () => {
  for (const name of [
    "owl_currencies",
    "owl_currency_live",
    "owl_saved_rates",
  ]) {
    expect(
      ratesToSave(
        { ...sheet(["KRW", "USD"], [null, 1380]), [name]: "missing" },
        DAY,
      ),
    ).toEqual([]);
  }
  expect(ratesToSave({}, DAY)).toEqual([]);
});

test("every name it reads is one the contract gives, and the saved ones the app writes", () => {
  for (const name of RATE_NAMES) expect(contract.names).toHaveProperty(name);
  const names: Record<string, { app: string }> = contract.names;
  expect(
    ["owl_saved_rates", "owl_saved_rate_dates", "owl_save_rates"].map(
      (name) => names[name]?.app,
    ),
  ).toEqual(["write", "write", "write"]);
});
