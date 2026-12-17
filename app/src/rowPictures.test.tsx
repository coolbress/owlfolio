import { readFileSync } from "node:fs";
import { renderToString } from "preact-render-to-string";
import { expect, test } from "vitest";
import { HomeRows } from "./HomeRows";
import { HOME_NAMES, readHome, type Values } from "./homeFigures";

const months = (income: number[]) =>
  income.map((v, i) => [`2026-${String(i + 1).padStart(2, "0")}`, 0, 0, v]);

const show = (more: Record<string, unknown>) => {
  const values = {
    ...Object.fromEntries(HOME_NAMES.map((name) => [name, "missing"])),
    ...more,
  } as unknown as Values;
  return renderToString(
    <HomeRows
      language="ko"
      base="KRW"
      figures={readHome(values).rows}
      go={() => {}}
    />,
  );
};

test("the holdings row draws the class shares as one band, and says them", () => {
  const html = show({
    owl_class_shares: [
      ["해외주식", 0.6],
      ["현금", 0.4],
      ["채권", -0.1],
      [null, null],
    ],
  });
  expect(html).toContain(
    'aria-label="자산군별 몫: 해외주식 60.0%, 현금 40.0%"',
  );
  expect(html).toContain('class="share-part share-0" x="0%" width="60%"');
  expect(html).toContain('class="share-part share-1" x="60%" width="40%"');
  expect(html.match(/<rect/g)).toHaveLength(2);
});

test("the gains row draws twelve months of income, this month as now", () => {
  const html = show({
    owl_months: months([0, 100, 0, 0, 0, 0, 0, 0, 0, 0, 0, 50]),
  });
  expect(html).toContain("월별 배당·이자: 2026-01 ₩0, 2026-02 ₩100");
  // A month with nothing has no height; the tallest fills the picture.
  expect(html.match(/height="0"/g)).toHaveLength(10);
  expect(html).toContain('height="22"');
  expect(html).toMatch(/class="month-column month-now"[^>]*height="11"/);
});

test("a month in error is no value, and a very small part still shows", () => {
  const html = show({
    owl_months: [...months([0, 100]), ["2026-03", 0, 0, null]],
    owl_class_shares: [
      ["해외주식", 0.99],
      ["현금", 0.01],
    ],
  });
  expect(html).toContain("2026-02 ₩100, 2026-03 값 없음");
  // 0.05 of 1.04, not 0.01 of 1.
  expect(html).toMatch(/class="share-part share-1"[^>]*width="4\.80/);
});

test("with nothing to draw, or an older sheet, a row has no picture", () => {
  expect(show({})).not.toContain('class="chart"');
  expect(
    show({
      owl_class_shares: [[null, null]],
      owl_months: months(Array(12).fill(0)),
    }),
  ).not.toContain('class="chart"');
  // Total assets below 0: the shares' signs are turned.
  expect(
    show({
      owl_total_assets: [[-50]],
      owl_class_shares: [["현금", 3]],
    }),
  ).not.toContain('class="chart"');
});

// The box wraps a picture that does not fit under itself, out of sight, so it
// never takes room from the words or the figure.
test("a picture takes only the room left over", () => {
  const css = readFileSync(new URL("./style.css", import.meta.url), "utf8");
  expect(css).toMatch(
    /\.row-picture \{[^}]*flex: 1 1 0;\s*flex-wrap: wrap;[^}]*overflow: hidden/,
  );
  expect(css).toMatch(/\.row-picture::before \{\s*content: "";\s*height: 22px/);
});
