import { renderToString } from "preact-render-to-string";
import { expect, test } from "vitest";
import { Holdings, toggled } from "./HoldingList";
import type { Holding } from "./holdings";
import type { Language } from "./words";

const holding = (code: string, more: Partial<Holding> = {}): Holding => ({
  code,
  name: `${code} name`,
  currency: "USD",
  value: 1_234_567,
  gain: 100_000,
  rate: 0.125,
  weight: 0.25,
  quantity: 3,
  average: 100,
  price: 120.5,
  today: 0.015,
  realised: -7000,
  income: 9000,
  noQuote: false,
  ...more,
});

const show = (
  holdings: Holding[],
  language: Language = "ko",
  opened?: string,
) =>
  renderToString(
    <Holdings
      language={language}
      base="KRW"
      holdings={holdings}
      {...(opened !== undefined && { opened })}
    />,
  );

test("a closed row says name, value, gain with its rate and weight, and nothing of the day", () => {
  const html = show([holding("AAA")]);
  expect(html).toContain("보유종목");
  expect(html).toContain("AAA name");
  expect(html).toContain("₩1,234,567");
  expect(html).toContain("+₩100,000");
  expect(html).toContain("+12.5%");
  expect(html).toContain("보유종목 중 25.0%");
  expect(html).not.toContain("오늘 등락");
  expect(html).not.toContain("+1.5%");
  expect(html).not.toContain("<dl");
});

test("an open row adds the six figures, the price and average cost named in the code's currency", () => {
  const html = show([holding("AAA")], "en", "AAA");
  for (const text of [
    "Quantity",
    "3",
    "Average cost",
    "$100.00 USD",
    "Price",
    "$120.50 USD",
    "Today",
    "+1.5%",
    "Realized gain",
    "-₩7,000",
    "Dividends and interest",
    "₩9,000",
  ]) {
    expect(html).toContain(text);
  }
  // The share of all holdings, cash left out: the label says so (#173).
  expect(html).toContain("25.0% of holdings");
});

test("only the open row shows its figures; a tap opens another and closes the same", () => {
  const rows = [holding("A"), holding("B")];
  expect(show(rows, "ko", "B").match(/<dl/g)).toHaveLength(1);
  expect(toggled(undefined, "A")).toBe("A");
  expect(toggled("A", "B")).toBe("B");
  expect(toggled("A", "A")).toBeUndefined();
});

test("a row with no quote is marked, in both languages", () => {
  const rows = [holding("N", { noQuote: true, price: 0 })];
  expect(show(rows, "ko")).toContain("시세 없음");
  expect(show(rows, "en")).toContain("No quote");
  expect(show([holding("A")])).not.toContain("시세 없음");
});

test("opened, a row with no quote shows its price as a dash, not the sheet's 0", () => {
  const html = show([holding("N", { noQuote: true, price: 0 })], "en", "N");
  expect(html).toContain("<dt>Price</dt><dd>–</dd>");
  expect(html).not.toContain("$0.00");
});

test("a typed price is marked and dated; without a day it is marked only", () => {
  const dated = holding("A", { manual: { day: 46000 } });
  expect(show([dated], "ko", "A")).toContain("수동 현재가 2025-12-09");
  expect(show([dated], "en", "A")).toContain("Manual price 2025-12-09");
  const undated = holding("A", { manual: {} });
  const html = show([undated], "en", "A");
  expect(html).toContain("Manual price");
  expect(html).not.toContain("Manual price 20");
  expect(show([holding("A")], "en", "A")).not.toContain("Manual price");
});

test("an empty cell is a dash, a written 0 is 0", () => {
  const html = show(
    [holding("A", { income: null, today: null, realised: 0, average: null })],
    "en",
    "A",
  );
  // Average cost, today and income have no value: three dashes.
  expect(html.match(/<dd>–<\/dd>/g)).toHaveLength(3);
  expect(html).toContain("₩0");
  const zero = show([holding("A", { income: 0 })], "en", "A");
  expect(zero).toContain("<dd>₩0</dd>");
});

test("a code in another currency is written with its code; none known gives the plain number", () => {
  const eur = show([holding("A", { currency: "EUR" })], "en", "A");
  expect(eur).toContain("100 EUR");
  const none = holding("A");
  delete none.currency;
  expect(show([none], "en", "A")).toContain("120.5");
});

test("a column changed moves its figure only", () => {
  const before = show([holding("A")], "en", "A");
  const after = show([holding("A", { quantity: 4 })], "en", "A");
  expect(after).toContain("<dd>4</dd>");
  expect(after.replace("<dd>4</dd>", "<dd>3</dd>")).toBe(before);
});

test("no holdings draw nothing; 200 draw 200 rows", () => {
  expect(show([])).toBe("");
  const rows = Array.from({ length: 200 }, (_, i) => holding(`C${i}`));
  expect(show(rows).match(/<li/g)).toHaveLength(200);
});
