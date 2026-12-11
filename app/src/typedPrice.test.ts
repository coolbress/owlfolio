import { expect, test } from "vitest";
import type { Values } from "./homeFigures";
import {
  type PriceWriter,
  readPrice,
  savePrice,
  shownPrice,
} from "./typedPrice";

test("a price is a number above 0; nothing typed clears it", () => {
  expect(readPrice("71000")).toBe(71000);
  expect(readPrice("71,000")).toBe(71000);
  // A decimal comma reads as a decimal.
  expect(readPrice("71000,5")).toBe(71000.5);
  expect(readPrice("2,5")).toBe(2.5);
  expect(readPrice("  ")).toBeNull();
  expect(readPrice("abc")).toBe("notNumber");
  expect(readPrice("7만")).toBe("notNumber");
  expect(readPrice("0")).toBe("notAbove0");
  expect(readPrice("-5")).toBe("notAbove0");
});

const values: Values = {
  owl_ticker_settings: [
    ["AAPL", null, "주식", 0.1, 180],
    [" samsung ", "삼성", "주식"],
  ],
  owl_manual_price_dates: [[46366], [null]],
};

test("the row shown is the code's settings row as read, with its day", () => {
  expect(shownPrice(values, "AAPL")).toEqual({
    row: ["AAPL", null, "주식", 0.1, 180],
    day: 46366,
  });
  expect(shownPrice(values, "SAMSUNG")).toEqual({
    row: [" samsung ", "삼성", "주식"],
    day: null,
  });
  expect(shownPrice(values, "MSFT")).toEqual({});
  // A sheet before the date's name.
  const { owl_manual_price_dates: _, ...older } = values;
  expect(shownPrice(older, "AAPL")).toEqual({
    row: ["AAPL", null, "주식", 0.1, 180],
  });
});

// A writer answering `answer`, keeping what it was asked.
const writing = (answer: Awaited<ReturnType<PriceWriter["price"]>>) => {
  const asked: unknown[][] = [];
  const writer: PriceWriter = {
    price: async (...args) => {
      asked.push(args);
      return answer;
    },
  };
  return { writer, asked };
};

// 2026-12-11 15:30 UTC: already 2026-12-12 in Seoul.
const NOW = new Date(Date.UTC(2026, 11, 11, 15, 30));

const save = (
  writer: PriceWriter,
  price: number | null = 71000,
  zone: Awaited<
    ReturnType<Parameters<typeof savePrice>[0]["zone"]>
  > = "Asia/Seoul",
) =>
  savePrice({
    writer,
    values,
    code: "AAPL",
    price,
    zone: async () => zone,
    now: NOW,
  });

test("the price's day is today in the sheet's time zone, not the phone's", async () => {
  const { writer, asked } = writing({ state: "priced", index: 0, differs: [] });
  expect(await save(writer)).toEqual({ state: "saved" });
  expect(asked).toEqual([
    [
      "AAPL",
      { row: ["AAPL", null, "주식", 0.1, 180], day: 46366 },
      71000,
      46368,
    ],
  ]);
  const { writer: other, asked: then } = writing({
    state: "priced",
    differs: [],
  });
  expect(await save(other, null, "America/New_York")).toEqual({
    state: "cleared",
  });
  expect(then[0]?.[3]).toBe(46367);
});

test("each answer of the writer is said, and trouble after sending is unsure", async () => {
  type Answer = Awaited<ReturnType<PriceWriter["price"]>>;
  const cases: [Answer, unknown][] = [
    [
      { state: "changed", price: 200 },
      { state: "changed", price: 200 },
    ],
    [
      { state: "formula", cells: ["E4"] },
      { state: "formula", cells: ["E4"] },
    ],
    [{ state: "full" }, { state: "full" }],
    [{ state: "saving" }, { state: "saving" }],
    [{ state: "other", app: 8 }, { state: "other" }],
    [{ state: "busy" }, { state: "busy" }],
    [{ state: "failed", written: true }, { state: "unsure" }],
    [{ state: "priced", index: 0, differs: ["E4"] }, { state: "unsure" }],
  ];
  for (const [answer, said] of cases) {
    expect(await save(writing(answer).writer)).toEqual(said);
  }
});

test("a sheet zone that cannot be read writes nothing", async () => {
  const { writer, asked } = writing({ state: "priced", differs: [] });
  expect(await save(writer, 5, { state: "signedOut" })).toEqual({
    state: "signedOut",
  });
  expect(asked).toHaveLength(0);
});

test("a sheet zone this device does not know writes nothing, never the phone's day", async () => {
  const { writer, asked } = writing({ state: "priced", differs: [] });
  for (const zone of ["Asia/Seuol", ""]) {
    expect(await save(writer, 5, zone)).toEqual({ state: "badZone", zone });
  }
  expect(asked).toHaveLength(0);
});
