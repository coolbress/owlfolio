import { readFileSync } from "node:fs";
import { renderToString } from "preact-render-to-string";
import { expect, test } from "vitest";
import { Home } from "./Home";
import { HomeRows } from "./HomeRows";
import { HOME_NAMES, readHome, type Values } from "./homeFigures";
import type { Value } from "./sheets";
import type { Language } from "./words";

const holding = (code: string, quantity: number) => {
  const cells: Value[] = Array.from({ length: 38 }, () => null);
  cells[0] = code;
  cells[5] = quantity;
  return cells;
};

// A sheet with every name the rows read.
const sheet = (more: Values = {}): Values => ({
  owl_base_currency: [["KRW"]],
  owl_twr: [[0.357]],
  owl_benchmark_name: [["S&P 500"]],
  owl_class_shares: [
    ["해외주식", 0.368],
    ["현금", 0.2],
  ],
  owl_holdings: [holding("AAPL", 3), holding("MSFT", 1), holding("OLD", 0)],
  owl_div_ttm: [[45_678]],
  owl_signals: [
    ["집중", 1, "긴 문장 하나."],
    ["현금", 3, "좋음."],
    ["통화", 1, "긴 문장 둘."],
  ],
  owl_signal_short: [["Apple이 총자산의 22.4%"], [""], ["달러가 많음"]],
  ...more,
});

const show = (values: Values, language: Language = "ko") => {
  const home = readHome(values);
  return renderToString(
    <HomeRows
      language={language}
      base={home.base}
      figures={home.rows}
      go={() => {}}
    />,
  );
};

test("each row shows the figure and caption the sheet gives by name", () => {
  const html = show(sheet());
  expect(html).toContain('<span class="fig up">+35.7%</span>');
  // Held now: the row with no quantity is not one.
  expect(html).toContain('<span class="fig">2종목</span>');
  expect(html).toContain("해외주식 36.8%");
  expect(html).toContain('<span class="fig">₩45,678</span>');
  expect(html).toContain('<span class="fig warn">주의 2</span>');
  expect(html).toContain("Apple이 총자산의 22.4%");
  expect(html).not.toContain("긴 문장");
  expect(show(sheet(), "en")).toContain("2 holdings");
  for (const name of [
    "owl_twr",
    "owl_benchmark_name",
    "owl_class_shares",
    "owl_signal_short",
  ]) {
    expect(HOME_NAMES).toContain(name);
  }
});

// Until the sheet has the difference (#495, #496), the first row must not read
// as one: its figure is the person's own return.
test("the first row is my return, and says the comparison is not ready", () => {
  const ko = show(sheet());
  expect(ko).toContain(
    '<b>내 수익률</b><small class="quiet">최근 5년 · S&amp;P 500 비교는 준비 중</small>',
  );
  expect(ko).not.toContain("벤치마크 대비");
  const en = show(sheet(), "en");
  expect(en).toContain(
    '<b>My return</b><small class="quiet">Last 5 years · S&amp;P 500 comparison not ready</small>',
  );
  expect(en).not.toContain("Against the benchmark");
  // No benchmark name: the years alone.
  expect(show(sheet({ owl_benchmark_name: "missing" }))).toContain(
    '<small class="quiet">최근 5년</small>',
  );
});

test("the short line is the first warning's, by the code, in the signals' order", () => {
  const html = show(
    sheet({
      owl_signals: [
        ["a", 2, "참고."],
        ["b", 3, "좋음."],
        ["c", 1, "경고."],
      ],
    }),
  );
  expect(html).toContain("주의 1");
  expect(html).toContain("달러가 많음");
  expect(html).not.toContain("Apple");
  const none = show(sheet({ owl_signals: [["a", 3, "좋음."]] }));
  expect(none).toContain('<span class="fig">주의 0</span>');
  expect(none).not.toContain("Apple");
});

test("an old sheet without a name leaves that row's part empty, no error", () => {
  const html = show({
    owl_base_currency: [["KRW"]],
    owl_twr: "missing",
    owl_benchmark_name: "missing",
    owl_class_shares: "missing",
    owl_signal_short: "missing",
    owl_holdings: "missing",
    owl_div_ttm: "missing",
    owl_signals: "missing",
  });
  for (const title of ["내 수익률", "보유 종목", "번 돈·배당", "눈여겨볼 것"]) {
    expect(html).toContain(title);
  }
  expect(html.match(/<li/g)).toHaveLength(4);
  expect(html).not.toContain("<small");
  expect(html).not.toContain('class="fig');
  // Only the names of #509 missing: the figures that are there still show.
  const older = show(
    sheet({ owl_class_shares: "missing", owl_signal_short: "missing" }),
  );
  expect(older).toContain("2종목");
  expect(older).toContain("주의 2");
  expect(older).not.toContain("해외주식");
  expect(older).not.toContain("Apple");
});

// The return row's screen is not built yet (#506): no link, only the room.
test("three rows open their screen, and the pictured figures share a width", () => {
  const html = show(sheet());
  expect(html.match(/href="#\/\w+"/g)).toEqual([
    'href="#/holdings"',
    'href="#/gains"',
    'href="#/watch"',
  ]);
  expect(html.match(/<svg class="go"/g)).toHaveLength(3);
  expect(html.match(/<span class="go"/g)).toHaveLength(1);
  // "₩45,678" is wider than "2종목": both figures get its 7ch.
  expect(html).toContain('style="--figures:7ch"');
  const css = readFileSync(new URL("./style.css", import.meta.url), "utf8");
  expect(css).toMatch(/\.rows a::after \{[^}]*position: absolute;\s*inset: 0/);
  expect(css).toMatch(/\.rows \.row-picture ~ \.fig \{\s*flex: 0 999/);
});

test("an empty cell says so or says nothing, never 0", () => {
  const html = show(sheet({ owl_twr: [[null]], owl_div_ttm: [[null]] }));
  // A 0.0% of its own: the class picture's words may end a share in one.
  expect(html).not.toMatch(/(?<![\d.])0\.0%/);
  // The benchmark row and the gains row both say it.
  expect(html.match(/값 없음/g)).toHaveLength(2);
});

test("the pictures' place sits over the rows, at the drawings' heights", () => {
  // Between the two figures and the rows, so it is what the rows fold under.
  const home = renderToString(
    <Home
      language="ko"
      figures={readHome({
        ...sheet(),
        owl_first_day: [[46000]],
        owl_total_gain: [[1]],
      })}
      sheet={{ retry: () => {}, url: "https://x" }}
      go={() => {}}
    />,
  );
  expect(home).toMatch(/class="cells".*class="chart-place".*class="rows"/s);
  const css = readFileSync(new URL("./style.css", import.meta.url), "utf8");
  // 48px of names, more where large text wraps them, then the panel.
  expect(css).toMatch(
    /\.chart-place \{[^}]*grid-template-rows: minmax\(48px, auto\) 14\.5rem/,
  );
  expect(css).toMatch(
    /@media \(max-height: 700px\) \{\s*\.chart-place \{\s*grid-template-rows: minmax\(48px, auto\) 11\.3rem/,
  );
});

test("small screens fold the extra captions and put gains under the rows", () => {
  const html = show(sheet());
  expect(html.match(/class="quiet fold"/g)).toHaveLength(2);
  expect(html).toContain('<li class="row-gains">');
  const css = readFileSync(new URL("./style.css", import.meta.url), "utf8");
  expect(css).toMatch(
    /@media \(max-height: 44em\) \{\s*\.rows \.fold \{\s*display: none;\s*\}\s*\.rows \.row-gains \{\s*order: 1;/,
  );
});
