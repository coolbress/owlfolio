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
    <HomeRows language="ko" base="KRW" figures={readHome(values).rows} />,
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

test("with nothing to draw, or an older sheet, a row has no picture", () => {
  expect(show({})).not.toContain("<svg");
  expect(
    show({
      owl_class_shares: [[null, null]],
      owl_months: months(Array(12).fill(0)),
    }),
  ).not.toContain("<svg");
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
