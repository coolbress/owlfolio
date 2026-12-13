import { options } from "preact";
import { renderToString } from "preact-render-to-string";
import { afterEach, expect, test, vi } from "vitest";
import type { Values } from "./homeFigures";
import type { Value } from "./sheets";
import { FIRST, keepSorting, keptSorting, TradeList } from "./TradeList";
import type { Sorting } from "./trades";
import type { Language } from "./words";

afterEach(() => {
  vi.unstubAllGlobals();
});

// A row of `owl_trades`: date, order, account, ID, type, code, currency,
// quantity, amount, fee, to account, note.
const row = (date: Value, code: string, more: Value[] = []): Value[] => {
  const [kind = "매수", currency = null, quantity = 10, amount = 700_000] =
    more;
  return [date, null, "ISA", null, kind, code, currency, quantity, amount];
};
const sheet = (trades: Value[][] | "missing"): Values => ({
  owl_base_currency: [["KRW"]],
  owl_trades: trades,
});
const show = (
  values: Values,
  sorting: Sorting = "newest",
  language: Language = "en",
) =>
  renderToString(
    <TradeList
      language={language}
      values={values}
      add={() => {}}
      sorting={sorting}
    />,
  );
// The codes in the order the page lists them.
const order = (html: string, codes: string[]) =>
  [...codes].sort((a, b) => html.indexOf(`>${a}<`) - html.indexOf(`>${b}<`));

test("the latest trade is first; the other choice lists the oldest first", () => {
  const values = sheet([
    row(46010, "BBB"),
    row(46020, "CCC"),
    row(46000, "AAA"),
  ]);
  expect(order(show(values), ["AAA", "BBB", "CCC"])).toEqual([
    "CCC",
    "BBB",
    "AAA",
  ]);
  const oldest = show(values, "oldest");
  expect(order(oldest, ["AAA", "BBB", "CCC"])).toEqual(["AAA", "BBB", "CCC"]);
  expect(oldest).toContain('aria-pressed="true">Oldest first');
  expect(oldest).toContain('aria-pressed="false">Newest first');
});

test("a row shows date, type, code, quantity, amount with its currency, and account", () => {
  const html = show(
    sheet([
      row(46000, "AAPL", ["매수", "USD", 3, 1234.5]),
      row(46001, "DEP", ["입금", null, null, 1_000_000]),
    ]),
  );
  expect(html).toContain("2025-12-09");
  // The Korean sheet's word, in the screen's language.
  expect(html).toContain("Buy");
  expect(html).toContain("Deposit");
  expect(html).toContain("$1,234.50");
  // A blank currency is the base.
  expect(html).toContain("₩1,000,000");
  expect(html).toContain("Quantity 3");
  expect(html).toContain("ISA");
});

test("a row is a button once the app can open its trade, and opens that row of the sheet", () => {
  // A row that is no trade still counts as a row.
  const values = sheet([row(46000, "AAA"), [], row(46001, "CCC")]);
  expect(show(values)).not.toContain('class="holding"');
  // No DOM here: what each row's button does is taken as it is made.
  const taps: (() => void)[] = [];
  options.vnode = ({ type, props }) => {
    const button = props as { class?: string; onClick?: () => void };
    if (type === "button" && button.class === "holding" && button.onClick)
      taps.push(button.onClick);
  };
  vi.stubGlobal("history", {});
  const opened: number[] = [];
  const open = (index: number) => opened.push(index);
  renderToString(
    <TradeList language="en" values={values} add={() => {}} open={open} />,
  );
  delete options.vnode;
  for (const tap of taps) tap();
  // The newest is first.
  expect(opened).toEqual([2, 0]);
});

test("under an open trade, an emptied list offers nothing over the form", () => {
  for (const trades of [[], "missing"] as const) {
    const values = sheet(trades === "missing" ? trades : []);
    const list = (
      <TradeList language="en" values={values} add={() => {}} hidden />
    );
    expect(renderToString(list)).toBe("");
  }
});

test("what a cell holds instead of a number or a date is shown as written", () => {
  const html = show(
    sheet([row("next Monday", "TXT", ["Transfer", "KRW", "some", "lots"])]),
  );
  expect(html).toContain("next Monday");
  expect(html).toContain("Transfer");
  expect(html).toContain("Quantity some");
  expect(html).toContain("lots");
});

test("with 2,000 trades the first screenful is drawn before the rest", () => {
  const rows = Array.from({ length: 2000 }, (_, i) => row(46000 + i, `C${i}`));
  const html = show(sheet(rows));
  expect(html.match(/<li/g)?.length).toBe(FIRST);
  // The newest first.
  expect(html).toContain(">C1999<");
});

test("rows holding only a date or an ID are no trades (#354)", () => {
  const rows = [
    [46000, null, null, null, null, null, null, null, null],
    [null, 1, null, "t1", null, null, null, null, null],
  ];
  for (const sorting of ["newest", "oldest"] as const) {
    const html = show(sheet(rows), sorting, "ko");
    expect(html).toContain("아직 거래가 없습니다.");
    expect(html).toContain("첫 거래 추가");
  }
});

test("with no trades: one sentence and the add button, in the screen's language", () => {
  const html = show(sheet([]), "newest", "ko");
  expect(html).toContain("아직 거래가 없습니다.");
  expect(html).toContain("첫 거래 추가");
  expect(html).not.toContain("<ul");
  expect(html).not.toContain("최신순");
});

test("a sheet without the trades' name says so, not that there are none", () => {
  const html = show(sheet("missing"));
  expect(html).toContain("This sheet has no trade list.");
  expect(html).not.toContain("No trades yet.");
  // Before the trades are read, nothing is said.
  expect(show({ owl_base_currency: [["KRW"]] })).toBe("");
});

const storage = (kept: Record<string, string>) => ({
  getItem: (key: string) => kept[key] ?? null,
  setItem: (key: string, value: string) => {
    kept[key] = value;
  },
});

test("the phone keeps the order chosen; newest first until one is", () => {
  const kept: Record<string, string> = {};
  vi.stubGlobal("localStorage", storage(kept));
  expect(keptSorting()).toBe("newest");
  keepSorting("oldest");
  expect(keptSorting()).toBe("oldest");
  kept["owlfolio.tradeSorting"] = "sideways";
  expect(keptSorting()).toBe("newest");
});

test("a phone that blocks site data shows newest first and keeps nothing", () => {
  const blocked = () => {
    throw new Error("blocked");
  };
  vi.stubGlobal("localStorage", { getItem: blocked, setItem: blocked });
  expect(keptSorting()).toBe("newest");
  expect(() => keepSorting("oldest")).not.toThrow();
});
