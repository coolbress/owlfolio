import { readFileSync } from "node:fs";
import { renderToString } from "preact-render-to-string";
import { expect, test } from "vitest";
import { ChartPlace } from "./ChartPlace";
import { readHome, type Values } from "./homeFigures";

const holding = (name: string, today: number | null, weight: number) => {
  const cells: (string | number | null)[] = Array(38).fill(null);
  Object.assign(cells, { 0: name, 1: name, 5: 3, 8: today, 20: weight });
  return cells;
};

const sheet = (more: Record<string, unknown> = {}) =>
  ({
    owl_holdings: [
      holding("Apple", 0.012, 0.6),
      holding("삼성전자", -0.06, 0.3),
      holding("금", null, 0.1),
    ],
    owl_holding_no_quote: [],
    owl_ticker_settings: [],
    owl_manual_price_dates: [],
    owl_class_shares: [
      ["해외주식", 0.5],
      ["현금", 0.162],
    ],
    ...more,
  }) as unknown as Values;

const map = (values: Values) =>
  renderToString(
    <ChartPlace language="ko" map={readHome(values).map} open="map" />,
  );

test("two buttons name the pictures; the trend is not ready yet", () => {
  const html = renderToString(<ChartPlace language="ko" map={undefined} />);
  expect(html).toContain('aria-pressed="true">자산 추이</button>');
  expect(html).toContain('aria-pressed="false">오늘의 지도</button>');
  expect(html).toContain("그림은 준비 중입니다.");
});

test("the map has a cell a holding, cash last, and says every figure", () => {
  const html = map(sheet());
  // The cells: the sheet's weight and move as they are.
  expect(html).toContain("<span>Apple</span><b>+1.2%</b>");
  expect(html).toContain("<span>현금</span><b>16.2%</b>");
  expect(html.match(/<span>[^<]+<\/span>/g)?.at(-1)).toBe("<span>현금</span>");
  // A stronger tone for a bigger move, the strongest from 3%; grey with none.
  expect(html.match(/class="heat-cell[^"]*"[^>]*?>/g)).toEqual([
    expect.stringMatching(/heat-cell up".*fill-opacity="0\.3[34]/),
    expect.stringMatching(/heat-cell down".*fill-opacity="0\.55/),
    expect.stringMatching(/heat-cell"(?!.*fill-opacity)/),
    expect.stringMatching(/heat-cell"(?!.*fill-opacity)/),
  ]);
  // The same figures in words, for those who do not see the picture.
  expect(html).toContain(
    '<ul class="sr"><li>Apple: 보유 종목 중 60.0%, 오늘 +1.2%</li><li>삼성전자: 보유 종목 중 30.0%, 오늘 -6.0%</li><li>금: 보유 종목 중 10.0%, 오늘 값 없음</li><li>현금: 총자산의 16.2%</li></ul>',
  );
});

// Decided 2026-12-16: a holding's weight is of the holdings, cash's of total
// assets, so one holding beside much cash is the smaller cell.
test("a cell's size sets cash against the holdings on one base", () => {
  const html = map(
    sheet({
      owl_holdings: [holding("Apple", 0.01, 1)],
      owl_class_shares: [["현금", 0.9]],
    }),
  );
  const [apple, cash] = [...html.matchAll(/<svg[^>]*width="([\d.]+)%"/g)]
    .slice(1)
    .map((m) => Number(m[1]));
  expect(cash).toBeGreaterThan(apple as number);
});

test("with no holding and no cash the map says it has no figures", () => {
  const html = map(sheet({ owl_holdings: [], owl_class_shares: [] }));
  expect(html).toContain("이 시트에는 지도를 그릴 값이 없습니다.");
});

test("a sheet with no cash row has no cash cell; an English one is found", () => {
  expect(map(sheet({ owl_class_shares: [["해외주식", 1]] }))).not.toContain(
    "현금",
  );
  expect(map(sheet({ owl_class_shares: [["Cash", 0.3]] }))).toContain(
    "<b>30.0%</b>",
  );
});

test("an older sheet without a name the map needs has no picture, and says so", () => {
  for (const name of ["owl_class_shares", "owl_holdings"]) {
    const html = map(sheet({ [name]: "missing" }));
    expect(html).toContain("이 시트에는 지도를 그릴 값이 없습니다.");
    expect(html).not.toContain("<svg");
  }
});

test("the map stays inside the panel's height and scrolls there", () => {
  const css = readFileSync(new URL("./style.css", import.meta.url), "utf8");
  expect(css).toMatch(/\.chart-map \{[^}]*min-height: 0/);
  expect(css).toMatch(/\.heat \{[^}]*height: 100%;\s*overflow-y: auto/);
  expect(css).toMatch(/\.heat > svg \{[^}]*min-height: 3\.2em/);
});
