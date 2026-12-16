import { renderToString } from "preact-render-to-string";
import { expect, test } from "vitest";
import { Holdings } from "./HoldingList";
import type { Holding } from "./holdings";

const holding = (name: string, more: Partial<Holding> = {}): Holding => ({
  code: name,
  name,
  currency: "USD",
  value: 2_765_432,
  gain: 120_000,
  rate: 0.312,
  weight: 0.224,
  quantity: 3,
  average: 180,
  price: 200,
  today: 0.012,
  realised: 0,
  income: 0,
  noQuote: false,
  ...more,
});

const show = (holdings: Holding[], base = "KRW", opened?: string) =>
  renderToString(
    <Holdings
      table
      language="ko"
      base={base}
      holdings={holdings}
      {...(opened && { opened })}
    />,
  );

test("a closed row says weight, value without a sign, today and the gain's rate", () => {
  const html = show([holding("Apple")]);
  const row = /<button[^>]*class="holding".*?<\/button>/s.exec(html)?.[0] ?? "";
  for (const said of ["22.4%", "2,765,432", "+1.20%", "+31.2%"]) {
    expect(row).toContain(said);
  }
  expect(row).not.toContain("₩2,765,432");
  expect(row).not.toContain("120,000");
  // The titles name the sign and what the weight is a share of; no cash row.
  expect(html).toContain("<span>금액 (₩)</span>");
  expect(html).toContain("비중: 보유 종목 중의 몫");
  expect(html).not.toContain("현금");
  expect(html).not.toContain("<h2");
});

test.each([
  ["USD", "금액 ($)", "2,765,432.00"],
  ["EUR", "금액 (€)", "2,765,432"],
])("in %s the title has the sign, the row the digits", (base, title, value) => {
  const html = show([holding("Apple")], base);
  expect(html).toContain(title);
  expect(html).toContain(`</span>${value}</span>`);
});

test("the gain's amount is in the opened row", () => {
  const html = show([holding("Apple")], "KRW", "Apple");
  expect(html).toContain('aria-expanded="true"');
  expect(html).toContain('<dt>손익</dt><dd class="up">+₩120,000</dd>');
});

// What the sheet gives a code with no quote: value 0, weight 0, rate -1.
const unquoted = holding("Q", {
  noQuote: true,
  value: 0,
  weight: 0,
  rate: -1,
  gain: -500_000,
  price: 0,
  today: null,
});

test("a row without a quote shows dashes heard as such, not 0 or -100%", () => {
  const html = show([unquoted], "KRW", "Q");
  for (const stand of ["0.0%", "-100.0%", "500,000", 'class="down"']) {
    expect(html).not.toContain(stand);
  }
  // Weight, value, today, the rate and the opened row's gain.
  const heard =
    '<span aria-hidden="true">–</span><span class="sr">시세 없음</span>';
  expect(html.split(heard)).toHaveLength(6);
});
