import { readFileSync } from "node:fs";
import { renderToString } from "preact-render-to-string";
import { expect, test } from "vitest";
import { Home } from "./Home";
import { HOME_NAMES, homeRead, readHome } from "./homeFigures";
import type { Value } from "./sheets";
import { type Language, words } from "./words";

type Values = Record<string, Value[][] | "missing">;

// A sheet with trades, as the batched read returns it.
const trades = (): Values => ({
  owl_base_currency: [["KRW"]],
  owl_first_day: [[46000]],
  owl_total_assets: [[12_345_678]],
  owl_net_deposits: [[10_000_000]],
  owl_track_cash: [["yes"]],
  owl_total_gain: [[2_345_678]],
  owl_div_ytd: [[45_678]],
  owl_div_ttm: [[52_000]],
});

const show = (values: Values, language: Language = "ko") =>
  renderToString(
    <Home language={language} figures={readHome(values)} add={() => {}} />,
  );

test("with no first trade day: 0, one sentence and the button, nothing else", () => {
  const values = { ...trades(), owl_first_day: [[null]] };
  const html = show(values);
  expect(html).toContain("₩0");
  expect(html).toContain("아직 거래가 없습니다.");
  expect(html).toContain(">첫 거래 추가</button>");
  expect(html).not.toContain("총자산");
  expect(show(values, "en")).toContain("No trades yet.");
  expect(show(values, "en")).toContain(">Add the first trade</button>");
});

test("the empty state's button opens add-a-trade", () => {
  let opened = 0;
  const home = Home({
    language: "ko",
    figures: readHome({ ...trades(), owl_first_day: [[null]] }),
    add: () => {
      opened += 1;
    },
  });
  const button = JSON.stringify(home);
  expect(button).toContain("첫 거래 추가");
  const children = (home as { props: { children: unknown[] } }).props.children;
  const onClick = (children[2] as { props: { onClick: () => void } }).props
    .onClick;
  onClick();
  expect(opened).toBe(1);
});

// Each figure is one value read by name: changing one value changes that figure
// and no other.
test.each([
  ["owl_total_assets", 12_345_678, 99_000_000, "₩12,345,678", "₩99,000,000"],
  ["owl_net_deposits", 10_000_000, 7_000_000, "₩10,000,000", "₩7,000,000"],
  ["owl_total_gain", 2_345_678, 3_456_789, "+₩2,345,678", "+₩3,456,789"],
  ["owl_div_ytd", 45_678, 11_111, "₩45,678", "₩11,111"],
  ["owl_div_ttm", 52_000, 22_222, "₩52,000", "₩22,222"],
])("%s changes its own figure only", (name, before, after, was, now) => {
  const base = show(trades());
  expect(base).toContain(was);
  const values = { ...trades(), [name]: [[after]] };
  const html = show(values);
  expect(html).toContain(now);
  expect(html).not.toContain(was);
  // Every other figure is as it was.
  const others = ["₩12,345,678", "₩10,000,000", "+₩2,345,678", "₩45,678"];
  for (const other of others.filter((text) => text !== was)) {
    expect(html).toContain(other);
  }
  expect(before).not.toBe(after);
});

test("no return and no day change are on Home", () => {
  const values = { ...trades(), owl_xirr: [[0.12]], owl_today: [[1]] };
  expect(HOME_NAMES).not.toContain("owl_xirr");
  expect(show(values)).not.toContain("0.12");
});

test("the money-in caption follows the sheet's cash setting, in both languages", () => {
  const withCash = (track: string, language: Language) =>
    show({ ...trades(), owl_track_cash: [[track]] }, language);
  expect(withCash("yes", "ko")).toContain("입금 - 출금");
  expect(withCash("no", "ko")).toContain("매수 - 매도 - 배당");
  expect(withCash("yes", "en")).toContain("Deposits - withdrawals");
  expect(withCash("no", "en")).toContain("Buys - sells - dividends");
});

test("a fall in what was made is red and a rise green, each with its sign", () => {
  expect(show({ ...trades(), owl_total_gain: [[-500]] })).toContain(
    '<span class="down">-₩500</span>',
  );
  expect(show({ ...trades(), owl_total_gain: [[500]] })).toContain(
    '<span class="up">+₩500</span>',
  );
});

test("the dividends line is the sheet's sentence, in both languages", () => {
  expect(show(trades())).toContain(
    "올해 배당·이자로 ₩45,678, 최근 12개월 ₩52,000을 받았습니다.",
  );
  expect(show({ ...trades(), owl_div_ttm: [[52_002]] })).toContain(
    "₩52,002를 받았습니다.",
  );
  expect(show(trades(), "en")).toContain(
    "Dividends and interest this year: ₩45,678; last 12 months: ₩52,000.",
  );
});

test("a name the sheet lacks leaves that line out and the rest shows", () => {
  const values = { ...trades(), owl_total_gain: "missing" as const };
  const html = show(values);
  expect(html).not.toContain("번 돈");
  expect(html).toContain("총자산");
  expect(html).toContain("넣은 돈");
  const old = { ...trades(), owl_div_ytd: "missing" as const };
  expect(show(old)).not.toContain("받았습니다");
});

test("an error value is said as no value, not as 0", () => {
  // The reader turns an error such as #N/A into null.
  const html = show({ ...trades(), owl_total_assets: [[null]] });
  expect(html).toContain("값 없음");
  expect(html).not.toContain("₩0");
  expect(show({ ...trades(), owl_total_gain: [[null]] }, "en")).toContain(
    "no value",
  );
});

test("values read for another screen do not draw Home", () => {
  expect(homeRead({ owl_base_currency: [["KRW"]] })).toBe(false);
  expect(homeRead(trades())).toBe(true);
});

// Decided 2026-12-10: Home says the sheet's own words, letter for letter.
test.each(["ko", "en"] as const)(
  "the %s words are the dashboard's in the sheet's own files",
  (language) => {
    const file = language === "ko" ? "labels.py" : "labels_en.py";
    const source = readFileSync(
      new URL(`../../src/owlfolio/sheet/${file}`, import.meta.url),
      "utf8",
    );
    const word = words[language];
    const entry = (key: string, text: string) =>
      expect(source).toContain(`"${key}": "${text}`);
    entry("total", `${word.homeTotal} (¤)`);
    entry("net_in", word.homeNetIn);
    entry("net_in_cash", word.homeNetInCash);
    entry("net_in_stock", word.homeNetInStock);
    entry("made", word.homeGain);
    entry("div", word.homeDividends);
    // The sentence's three pieces, with ¤ where the amount goes.
    const line = word.homeDividendLine("<1>", "<2>");
    const [first, rest = ""] = line.split("<1>");
    const [middle, last = ""] = rest.split("<2>");
    entry("div_year", first ?? "");
    const sign = language === "ko" ? "¤" : " ¤";
    expect(source).toContain(`"div_12": "${sign}${middle}"`);
    // The ending: Korean's 을 or 를 after the amount, then the full stop.
    expect(last).toMatch(language === "ko" ? /^[을를] 받았습니다\.$/ : /^\.$/);
  },
);
