import { renderToString } from "preact-render-to-string";
import { expect, test } from "vitest";
import { Holdings, OrderButtons } from "./HoldingList";
import { type Holding, ordered } from "./holdings";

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

test("today's and the gain's orders put the largest first, no value last", () => {
  const list = [
    holding("A", { today: -0.02, rate: 0.5 }),
    holding("B", { today: null, rate: 0.1 }),
    holding("C", { today: 0.03, rate: null }),
  ];
  const names = (by: "weight" | "today" | "rate") =>
    ordered(list, by).map((h) => h.name);
  // By weight is the order the list came in: the sheet's own rank.
  expect(names("weight")).toEqual(["A", "B", "C"]);
  expect(names("today")).toEqual(["C", "A", "B"]);
  expect(names("rate")).toEqual(["A", "B", "C"]);
  expect(show(list)).toContain('aria-pressed="true">비중순</button>');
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

test("a row without a quote shows dashes, and is heard as one once", () => {
  const html = show([unquoted]);
  for (const stand of ["0.0%", "-100.0%", 'class="down"']) {
    expect(html).not.toContain(stand);
  }
  // Weight, value, today and the rate are passed over; the mark says it.
  const row = /<button[^>]*class="holding".*?<\/button>/s.exec(html)?.[0] ?? "";
  expect(row.match(/<span[^>]*aria-hidden/g)).toHaveLength(4);
  expect(row.match(/시세 없음/g)).toHaveLength(1);
  const opened = show([unquoted], "KRW", "Q");
  expect(opened).toContain("<dt>손익</dt><dd>–</dd>");
  expect(opened).not.toContain("500,000");
});

test("a press on an order button asks for that order", () => {
  const asked: string[] = [];
  const group = OrderButtons({
    language: "ko",
    by: "weight",
    choose: (order) => asked.push(order),
  });
  // A fieldset is a group, named by its label.
  expect(group.type).toBe("fieldset");
  expect(group.props).toMatchObject({ "aria-label": "정렬 순서" });
  const buttons = group.props.children as { props: { onClick: () => void } }[];
  for (const button of buttons) button.props.onClick();
  expect(asked).toEqual(["weight", "today", "rate"]);
});

test("drawn in another order, the rows move and the open one is open", () => {
  const list = [holding("A", { rate: 0.1 }), holding("B", { rate: 0.5 })];
  for (const [sortedBy, names] of [
    ["weight", ["A", "B"]],
    ["rate", ["B", "A"]],
  ] as const) {
    const html = renderToString(
      <Holdings
        table
        language="ko"
        base="KRW"
        holdings={list}
        opened="A"
        sortedBy={sortedBy}
      />,
    );
    expect([...html.matchAll(/<b>(\w)<\/b>/g)].map((m) => m[1])).toEqual(names);
    expect(html).toMatch(/aria-expanded="true"[^>]*><span class="name"><b>A</);
  }
});

test("a typed price of 0 is a price: its values show, unmarked", () => {
  const zero = holding("Z", {
    noQuote: true,
    manual: {},
    value: 0,
    weight: 0,
    rate: -1,
    price: 0,
    today: null,
  });
  const html = show([zero], "KRW", "Z");
  expect(html).toContain("-100.0%");
  expect(html).toContain("$0.00 USD");
  expect(html).not.toContain("시세 없음");
  // The list leads with it, as the sheet marks it; the table does not.
  const list = [zero, unquoted, holding("A", { rate: -0.5 })];
  const names = (by: "weight" | "rate") => ordered(list, by).map((h) => h.name);
  expect(names("weight")).toEqual(["Q", "A", "Z"]);
  expect(names("rate")).toEqual(["A", "Z", "Q"]);
});

test("a row without a quote goes last by today and by gain", () => {
  const list = [unquoted, holding("A", { rate: -2, today: -0.5 })];
  for (const by of ["today", "rate"] as const) {
    expect(ordered(list, by).map((h) => h.name)).toEqual(["A", "Q"]);
  }
  expect(ordered(list, "weight")[0]?.name).toBe("Q");
});
