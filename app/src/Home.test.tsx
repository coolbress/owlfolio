import { readFileSync } from "node:fs";
import { renderToString } from "preact-render-to-string";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { formatTime } from "./format";
import { Home, ReadAgain } from "./Home";
import { HOME_NAMES, homeRead, readHome, type Values } from "./homeFigures";
import type { SheetShown } from "./SheetLines";
import type { Value } from "./sheets";
import { type Language, words } from "./words";

// A sheet with trades, as the batched read returns it.
const trades = (): Values => ({
  owl_base_currency: [["KRW"]],
  owl_first_day: [[46000]],
  owl_total_assets: [[12_345_678]],
  owl_net_deposits: [[10_000_000]],
  owl_track_cash: [["yes"]],
  owl_total_gain: [[2_345_678]],
  owl_parts: [
    ["실현손익", null, 1_000_000],
    ["평가손익", null, 1_500_000],
    ["환차손익", null, -200_000],
    ["배당·이자", null, 44_000],
  ],
  owl_warning: [[null]],
  owl_signals: [
    ["집중", 2, "한 종목이 큽니다."],
    ["현금", 3, "현금이 충분합니다."],
  ],
  owl_div_ytd: [[45_678]],
  owl_div_ttm: [[52_000]],
  // An older sheet: the names of #509 are not in it (the read says `missing`).
  owl_return_rate: "missing",
  owl_today_change: "missing",
  owl_today_change_rate: "missing",
  owl_twr: "missing",
  owl_benchmark_name: "missing",
  owl_class_shares: "missing",
  owl_signal_short: "missing",
  owl_months: "missing",
  owl_holdings: "missing",
  owl_holding_no_quote: "missing",
  owl_ticker_settings: "missing",
  owl_manual_price_dates: "missing",
});

// The last read, at 14:05 by the phone's clock. It is that day's afternoon in
// every test, whatever day the tests run on: the date shows only for another day.
const READ_AT = new Date(2026, 11, 10, 14, 5).getTime();
beforeEach(() => {
  vi.useFakeTimers({ toFake: ["Date"] });
  vi.setSystemTime(new Date(2026, 11, 10, 15, 0));
});
afterEach(() => vi.useRealTimers());
const LINK = "https://docs.google.com/spreadsheets/d/abc/edit";
const read = (more: Partial<SheetShown> = {}): SheetShown => ({
  retry: () => {},
  readAt: READ_AT,
  url: LINK,
  ...more,
});

const show = (
  values: Values,
  language: Language = "ko",
  sheet: SheetShown = read(),
) =>
  renderToString(
    <Home
      language={language}
      figures={readHome(values)}
      sheet={sheet}
      go={() => {}}
    />,
  );

test("with no first trade day: 0, one sentence and the button, nothing else", () => {
  // Even a warning the sheet holds is not drawn without trades.
  const values = {
    ...trades(),
    owl_first_day: [[null]],
    owl_warning: [["시세를 못 가져왔습니다."]],
  };
  const html = show(values);
  expect(html).toContain("₩0");
  expect(html).toContain("아직 거래가 없습니다.");
  expect(html).toContain(">첫 거래 추가</button>");
  expect(html).not.toContain("총자산");
  expect(html).not.toContain('class="parts"');
  expect(html).not.toContain('class="problem');
  expect(show(values, "en")).toContain("No trades yet.");
  expect(show(values, "en")).toContain(">Add the first trade</button>");
});

// A trade row the totals leave out: a buy with no quantity (#324).
const LEFT_OUT: Value[] = [
  46000,
  null,
  "Main",
  "tAAAAAAA1",
  "Buy",
  "AAPL",
  "USD",
  null,
  360,
  null,
  null,
  null,
];
const BLANK: Value[] = Array.from({ length: 12 }, () => null);

test("trades all left out of the totals are not 'no trades': the warning shows", () => {
  const values = {
    ...trades(),
    owl_first_day: [[null]],
    owl_warning: [["1개 행이 합계에서 빠졌습니다."]],
    owl_trades: [LEFT_OUT, BLANK],
  };
  expect(readHome(values).empty).toBe(false);
  const html = show(values);
  expect(html).not.toContain("아직 거래가 없습니다.");
  expect(html).not.toContain("첫 거래 추가");
  expect(html).toContain("1개 행이 합계에서 빠졌습니다.");
});

test("no trade rows at all are 'no trades'", () => {
  // No rows, or only empty rows: an empty row is not a trade. Nor is a row
  // holding only a date, an ID or an Order (#354).
  const dateOnly = BLANK.map((v, c) => (c === 0 ? 46000 : v));
  const idOnly = BLANK.map((v, c) => (c === 1 ? 1 : c === 3 ? "t1" : v));
  for (const rows of [[], [BLANK], [dateOnly, idOnly]]) {
    const values = { ...trades(), owl_first_day: [[null]], owl_trades: rows };
    expect(readHome(values).empty).toBe(true);
    expect(show(values)).toContain("아직 거래가 없습니다.");
  }
});

test("a sheet without a trades list decides by its first trade day", () => {
  const none = { ...trades(), owl_first_day: [[null]] };
  expect(readHome({ ...none, owl_trades: "missing" }).empty).toBe(true);
  expect(readHome({ ...trades(), owl_trades: "missing" }).empty).toBe(false);
});

test("the empty state's button opens add-a-trade", () => {
  const go = vi.fn();
  const figures = readHome({ ...trades(), owl_first_day: [[null]] });
  const sheet = read();
  const home = Home({ language: "ko", figures, sheet, go }) as unknown as {
    props: { children: { props: { onClick?: () => void } }[] };
  };
  home.props.children[2]?.props.onClick?.();
  expect(go).toHaveBeenCalledExactlyOnceWith("add");
});

// Each figure is one value read by name: changing one value changes that figure
// and no other.
test.each([
  ["owl_total_assets", 99_000_000, "₩12,345,678", "₩99,000,000"],
  ["owl_net_deposits", 7_000_000, "₩10,000,000", "₩7,000,000"],
  ["owl_total_gain", 3_456_789, "+₩2,345,678", "+₩3,456,789"],
  ["owl_div_ytd", 11_111, "₩45,678", "₩11,111"],
  ["owl_div_ttm", 22_222, "₩52,000", "₩22,222"],
])("%s changes its own figure only", (name, after, was, now) => {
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
  expect(withCash("no", "en")).toContain("Buys - sells - income");
});

test("the four parts show the sheet's labels, signed and in Up and Down", () => {
  const html = show(trades());
  expect(html).toContain('실현손익 <span class="up">+₩1,000,000</span>');
  expect(html).toContain('환차손익 <span class="down">-₩200,000</span>');
  expect(html).toContain("배당·이자");
  const labels = trades();
  labels.owl_parts = [["Made by selling", null, 5]];
  expect(show(labels)).toContain("Made by selling");
});

test("a fall in what was made is red and a rise green, each with its sign", () => {
  expect(show({ ...trades(), owl_total_gain: [[-500]] })).toContain(
    '<span class="down">-₩500</span>',
  );
  expect(show({ ...trades(), owl_total_gain: [[500]] })).toContain(
    '<span class="up">+₩500</span>',
  );
});

// #520: the data warning stays over the figures; the signals' sentences go
// under the section rows, so that the first screen holds the four rows.
test("the data warning is over the total, the signals' sentences under the rows", () => {
  const html = show({
    ...trades(),
    owl_warning: [["시세를 못 가져왔습니다."]],
    owl_signals: [["a", 1, "경고 하나."]],
  });
  expect(html).toMatch(
    /시세를 못 가져왔습니다\.<\/li><\/ul>.*class="card hero".*class="rows".*<li>경고 하나\.<\/li>/s,
  );
  // With no data warning, nothing sits over the total.
  const only = show({ ...trades(), owl_signals: [["a", 1, "경고 하나."]] });
  expect(only.startsWith('<section class="card hero">')).toBe(true);
});

test("Home's top has the drawing's lines, not gaps, and edge to edge", () => {
  const css = readFileSync(new URL("./style.css", import.meta.url), "utf8");
  expect(css).toMatch(
    /\.hero,\s*\.cells,\s*\.chart-place,\s*\.rows \{\s*margin-inline: calc\(-1 \* var\(--edge/,
  );
  expect(css).toMatch(/\.hero \{[^}]*border-left: 3px solid #ffa028/);
  expect(css).toMatch(/\.cells \{[^}]*gap: 1px/);
  expect(css).toMatch(/\.rows li \{[^}]*min-height: 54px/);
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

test("warnings: the warning line and each code-1 sentence, as written", () => {
  const values = {
    ...trades(),
    owl_warning: [["시세를 못 가져왔습니다."]],
    owl_signals: [
      ["a", 1, "경고 하나."],
      ["b", 2, "참고 하나."],
      ["c", 3, "좋음."],
      ["d", 1, "경고 둘."],
    ],
  };
  const html = show(values);
  expect(html).toContain("<li>시세를 못 가져왔습니다.</li>");
  expect(html).toContain("<li>경고 하나.</li><li>경고 둘.</li>");
  expect(html).not.toContain("참고 하나.");
  expect(html).not.toContain("좋음.");
});

test("the choice holds by the code, not the words", () => {
  const sentence = (code: Value, words: string) => ({
    ...trades(),
    owl_signals: [["x", code, words]],
  });
  // Other words, same code: still shown.
  expect(show(sentence(1, "전혀 다른 글자."))).toContain("전혀 다른 글자.");
  // The words say "warning", the code says note: not shown.
  expect(show(sentence(2, "Warning: 경고"))).not.toContain("Warning");
  // A code that is not 1: a code in text is not a code.
  expect(show(sentence("1", "글자"))).not.toContain("글자");
  // The drawdown's row, the sixth, is left out whatever its code (until #50);
  // a sentence the warning line already says is not said twice.
  const six = ["a", "b", "c", "d", "e"].map((x) => [x, 3, x]);
  const rows = [...six, ["낙폭", 1, "고점보다 12% 아래입니다."]];
  const drawn = show({ ...trades(), owl_signals: rows });
  expect(drawn).not.toContain("고점보다");
  const twice = {
    owl_warning: [["같은 글"]],
    owl_signals: [["x", 1, "같은 글"]],
  };
  expect(readHome({ ...trades(), ...twice }).warnings).toEqual(["같은 글"]);
  // The code goes: the sentence goes. The code comes: it appears.
  expect(readHome(sentence(null, "글자")).warnings).toEqual([]);
  expect(readHome(sentence(1, "글자")).warnings).toEqual(["글자"]);
});

test("with no warning line and no code-1 sentence the area is not in the page", () => {
  expect(show(trades())).not.toContain("warnings");
  expect(show({ ...trades(), owl_signals: [["x", 1, null]] })).not.toContain(
    "warnings",
  );
});

// #502: the two figures under the total, each read by name; the app works out
// nothing (23.5% is the sheet's own 0.235, not 2,345,678 over 10,000,000).
const newer = (more: Values = {}): Values => ({
  ...trades(),
  owl_return_rate: [[0.235]],
  owl_today_change: [[43_500]],
  owl_today_change_rate: [[0.0042]],
  ...more,
});

test("the gain and today's change each show the sheet's rate and amount", () => {
  const html = show(newer());
  expect(html).toContain('<b class="rate up">+23.5%</b>');
  expect(html).toContain('<span class="up">+₩2,345,678</span>');
  expect(html).toContain('<b class="rate up">+0.4%</b>');
  expect(html).toContain('<span class="up">+₩43,500</span>');
  expect(html).toMatch(/번 돈.*오늘 변동/);
  expect(show(newer(), "en")).toContain("Today");
  // The rate is the cell's value: change it and nothing else follows.
  expect(show(newer({ owl_return_rate: [[0.5]] }))).toContain("+50.0%");
});

test("a fall is red, and a zero rate or amount takes no colour", () => {
  const down = show(
    newer({ owl_today_change: [[-1200]], owl_today_change_rate: [[-0.01]] }),
  );
  expect(down).toContain('<b class="rate down">-1.0%</b>');
  expect(down).toContain('<span class="down">-₩1,200</span>');
  const flat = show(
    newer({ owl_today_change: [[0]], owl_today_change_rate: [[0]] }),
  );
  expect(flat).toContain('<b class="rate">0.0%</b>');
  expect(flat).toContain("<span>₩0</span>");
  // Rounds to zero as written: no colour either, in USD as in KRW.
  const usd = show({
    ...newer({ owl_total_gain: [[0.004]], owl_today_change: [[0.004]] }),
    owl_base_currency: [["USD"]],
  });
  const cells = /<section class="cells">.*?<\/section>/.exec(usd)?.[0] ?? "";
  expect(cells).toContain("<span>$0.00</span>");
  expect(cells).not.toContain('class="up"');
  // The figures' row is not the question rows' (#446): its own class.
  expect(show(newer())).toContain('<section class="cells">');
  expect(show(newer({ owl_today_change_rate: [[0.00004]] }))).toContain(
    '<b class="rate">0.0%</b>',
  );
});

test("an old sheet without the new names shows Home without those figures, no error", () => {
  const html = show(trades());
  expect(html).toContain("번 돈");
  expect(html).toContain('<span class="up">+₩2,345,678</span>');
  expect(html).not.toContain("오늘 변동");
  expect(html).not.toContain('class="rate');
  expect(html).not.toContain("%");
  // A name the sheet lacks, as the read says it.
  const lacking = show(
    newer({
      owl_return_rate: "missing",
      owl_today_change: "missing",
      owl_today_change_rate: "missing",
    }),
  );
  expect(lacking).not.toContain("오늘 변동");
  expect(lacking).not.toContain('class="rate');
});

test("empty rate cells (net deposits of 0 or less, no quote) show no rate and no 0%", () => {
  const html = show(
    newer({
      owl_net_deposits: [[0]],
      owl_return_rate: [[null]],
      owl_today_change: [[null]],
      owl_today_change_rate: [[null]],
    }),
  );
  expect(html).not.toContain('class="rate');
  expect(html).not.toContain("%");
  // Today's change with no value says so, as every figure does.
  expect(html).toContain("값 없음");
  expect(html).toContain("오늘 변동");
});

test("the two figures are read by name, and the rate folds on a narrow cell", () => {
  for (const name of [
    "owl_return_rate",
    "owl_today_change",
    "owl_today_change_rate",
  ]) {
    expect(HOME_NAMES).toContain(name);
  }
  const css = readFileSync(new URL("./style.css", import.meta.url), "utf8");
  expect(css).toMatch(/\.cell \{[^}]*container-type: inline-size/);
  // An amount is never broken: one line, sized from its own length and the
  // cell's width, never under 0.75rem; the cells stack where that does not fit.
  expect(css).toMatch(/\.cell > span \{[^}]*white-space: nowrap/);
  expect(css).toMatch(
    /\.cell > span \{[^}]*font-size: clamp\(0\.75rem, calc\(100cqw \/ \(var\(--len/,
  );
  expect(css).not.toMatch(/\.cell > span \{[^}]*overflow-wrap/);
  expect(css).toMatch(/\.cells \{[^}]*flex-wrap: wrap/);
  expect(css).toMatch(/\.cell \{[^}]*min-width: calc\(var\(--len/);
  expect(css).toMatch(/\.cell \{[^}]*box-sizing: border-box/);
  // The length it is sized from is the amount as written.
  expect(show(newer())).toContain(
    `<div class="cell" style="--len:${"+₩2,345,678".length}">`,
  );
  expect(css).toMatch(
    /@container \(max-width: [\d.]+rem\) \{\s*\.cell \.rate \{\s*display: none/,
  );
});

test("a name the sheet lacks leaves that line out and the rest shows", () => {
  const values = { ...trades(), owl_total_gain: "missing" as const };
  const html = show(values);
  // The label alone: the section row "번 돈·배당" stays.
  expect(html).not.toContain(">번 돈<");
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
  expect(show({ ...trades(), owl_parts: [["라벨", null, null]] })).toContain(
    "라벨 <span>값 없음</span>",
  );
});

test("the holdings are under the totals and above the foot; none, no heading", () => {
  const code = [
    "AAA",
    "AAA name",
    "USD",
    null,
    null,
    3,
    100,
    120,
    0.01,
    ...Array(7).fill(null),
    1000,
    ...Array(21).fill(null),
  ];
  const html = show({
    ...trades(),
    owl_holdings: [code],
    owl_holding_no_quote: [[null]],
  });
  const at = (text: string) => html.indexOf(text);
  expect(at("AAA name")).toBeGreaterThan(at("₩45,678"));
  expect(at("AAA name")).toBeLessThan(at("<footer"));
  expect(show(trades())).not.toContain("보유종목");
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

// Under the figures, with trades or without: the notice and the link.
test.each(["with trades", "with none"])("the foot, %s", (kind) => {
  const values =
    kind === "with none" ? { ...trades(), owl_first_day: [[null]] } : trades();
  const ko = show(values);
  expect(ko).toContain("최대 20분 늦을 수 있습니다");
  expect(ko).toContain("투자 조언이 아닙니다");
  expect(ko).toContain(`<a href="${LINK}"`);
  expect(ko).toContain(">스프레드시트 열기</a>");
  const en = show(values, "en");
  expect(en).toContain(
    "delayed up to 20 minutes. For information, not advice.",
  );
  expect(en).toContain(">Open the spreadsheet</a>");
});

// #502: the last read's time and the read-again button are in the top row.
const top = (sheet: SheetShown = read(), language: Language = "ko") =>
  renderToString(<ReadAgain language={language} sheet={sheet} />);

test("the read time moves with the last read; before one there is none", () => {
  // Shown as the time alone, said with its words.
  expect(top()).toContain(
    '<span aria-hidden="true">14:05</span><span class="sr">읽은 시각 14:05</span>',
  );
  expect(top(read(), "en")).toContain('<span class="sr">Read at 14:05</span>');
  expect(top()).toContain('aria-label="새로 읽기"');
  expect(top(read(), "en")).toContain('aria-label="Refresh"');
  const later = new Date(2026, 11, 10, 9, 30).getTime();
  expect(top(read({ readAt: later }))).toContain("09:30");
  const { readAt: _, ...unread } = read();
  expect(top(unread)).not.toContain("<time");
  // A read from another day carries its date, so it does not look like today's.
  const tomorrow = new Date(2026, 11, 11, 9, 0).getTime();
  expect(formatTime(READ_AT, tomorrow)).toBe("2026-12-10 14:05");
  expect(formatTime(READ_AT, READ_AT)).toBe("14:05");
});

test("the top row says it is reading, and just refreshed, by the button", () => {
  const html = top(read({ pulling: true }));
  expect(html).toContain('aria-label="읽는 중…"');
  expect(top(read({ pulling: true }), "en")).toContain("Reading…");
  expect(top(read({ just: true }))).toContain(
    '<span role="status" class="just">방금 새로 읽었습니다.</span>',
  );
  expect(top()).not.toContain("방금");
});

test("the button reads again, and is shut while a read is under way", () => {
  const retry = vi.fn();
  // The time, then the button, then "just refreshed".
  const row = ReadAgain({
    language: "ko",
    sheet: read({ retry }),
  }) as unknown as {
    props: { children: { props: { onClick: () => void } }[] };
  };
  row.props.children[1]?.props.onClick();
  expect(retry).toHaveBeenCalledOnce();
  expect(top(read({ pulling: true }))).toContain('disabled aria-busy="true"');
  const css = readFileSync(new URL("./style.css", import.meta.url), "utf8");
  expect(css).toMatch(/\.gear:disabled \{[^}]*opacity/);
});

// #465: the look is in names the other screens can take, and in a page that
// stops at one width and keeps clear of the phone's gesture area.
test("Home's figures sit in cards and its controls take the named styles", () => {
  const html = show(trades());
  expect(html).toContain('<section class="card hero">');
  expect(html).toContain(`<a href="${LINK}" class="link"`);
  const none = show({ ...trades(), owl_first_day: [[null]] });
  expect(none).toContain('class="button-primary"');
  const css = readFileSync(new URL("./style.css", import.meta.url), "utf8");
  // Every button, field, select and link has the ring; a button answers a
  // touch and, with a pointer, a hover (#465).
  expect(css).toMatch(
    /:where\(button, input, select, a\):focus-visible \{[^}]*outline: 2px solid #ffe2b0/,
  );
  expect(css).toContain(":where(button:not(:disabled):active)");
  expect(css).toContain(":where(button:not(:disabled):hover)");
  expect(css).toContain("font-variant-numeric: tabular-nums");
  // The + button sits by the column's edge without the viewport's width,
  // which includes a desktop scrollbar.
  const code = css.replace(/\/\*[\s\S]*?\*\//g, "");
  expect(code).not.toContain("100vw");
  // Decided 2026-12-15 (#491): square panels, cream for the primary control,
  // amber for the total, the band's own colour.
  const rule = (selector: string) =>
    new RegExp(`^${selector} \\{([^}]*)\\}`, "m").exec(css)?.[1];
  expect(rule("\\.card")).toContain("border-radius: 0");
  expect(rule("\\.button-primary")).toContain("background: #ffe2b0");
  expect(rule("\\.total")).toContain("color: #ffa028");
  expect(rule("\\.band")).toContain("background: #3b3b45");
  for (const name of ["\\.problem", "\\.confirm"]) {
    expect(rule(name)).not.toContain("border-radius: 12px");
  }
  // Add trade is the bar's cream middle cell (#502).
  expect(css).toMatch(/nav \.bar-add \{[^}]*background: #ffe2b0/);
  for (const rule of ["main", "nav", "\\.top"]) {
    const body = new RegExp(`^${rule} \\{([^}]*)\\}`, "m").exec(css)?.[1];
    expect(body).toContain("max-width: var(--page)");
  }
  const page = readFileSync(new URL("../index.html", import.meta.url), "utf8");
  expect(page).toContain("viewport-fit=cover");
  expect(css).toContain("env(safe-area-inset-bottom");
});

test("the page keeps Chrome's pull down from reloading it", () => {
  const css = readFileSync(new URL("./style.css", import.meta.url), "utf8");
  for (const rule of [":root", "body"]) {
    const body = new RegExp(`^${rule} \\{([^}]*)\\}`, "m").exec(css)?.[1];
    expect(body).toContain("overscroll-behavior-y: contain");
  }
});
