import { renderToString } from "preact-render-to-string";
import { expect, test } from "vitest";
import { barsFrom, GainsScreen } from "./GainsScreen";
import { GAINS_NAMES, HOME_NAMES, readHome, type Values } from "./homeFigures";

const values = (more: Record<string, unknown> = {}) =>
  ({
    ...Object.fromEntries(
      [...HOME_NAMES, ...GAINS_NAMES].map((name) => [name, "missing"]),
    ),
    owl_base_currency: [["KRW"]],
    owl_total_gain: [[2_345_678]],
    owl_return_rate: [[0.235]],
    owl_xirr: [[0.129]],
    owl_parts: [
      ["평가손익", null, 2_545_678],
      ["환차손익", null, -200_000],
    ],
    owl_parts_share: [[1.085], [-0.085]],
    ...more,
  }) as unknown as Values;

const show = (of: Values) =>
  renderToString(<GainsScreen language="ko" figures={readHome(of)} />);

test("the gain and the yearly return, each said for what it is", () => {
  const html = show(values());
  expect(html).toContain("번 돈 (₩)");
  expect(html).toContain('<b class="gain-figure">+2,345,678</b>');
  expect(html).toContain("넣은 돈 대비 +23.5%");
  expect(html).toContain('<b class="gain-figure">+12.9%</b>');
  expect(html).toContain("1년 미만이면 연환산하지 않은 값");
});

test("each part's amount and the sheet's share of it, then the total", () => {
  const html = show(values());
  expect(html).toContain("%는 번 돈에서의 몫");
  for (const said of ["+2,545,678", "108.5%", "-200,000", "-8.5%"]) {
    expect(html).toContain(said);
  }
  // The total's share is no figure of the sheet's, so its cell is empty.
  expect(html).not.toContain("100.0%");
});

test("a part that rounds to 0 as written has no colour", () => {
  const html = show(values({ owl_parts: [["환차손익", null, -0.3]] }));
  expect(html).not.toContain('class="down"');
});

test("no share from the sheet, no share shown", () => {
  // What the sheet gives over a gain of 0 or less, and an older sheet.
  for (const none of [[[""], [""]], "missing"]) {
    const html = show(values({ owl_parts_share: none }));
    expect(html).not.toContain("%는 번 돈에서의 몫");
    expect(html).not.toContain("100.0%");
    expect(html).toContain("-200,000");
  }
});

test("the 12-month dividends need their own name alone", () => {
  expect(show(values({ owl_div_ttm: [[45_678]] }))).toContain("45,678");
});

test("bars share one zero, and a part below it runs left", () => {
  const { zero, bars } = barsFrom([300, -100, null]);
  expect(zero).toBe(25);
  expect(bars).toEqual([
    { x: 25, width: 75 },
    { x: 0, width: 25 },
    { x: 25, width: 0 },
  ]);
  expect(barsFrom([0, 0]).bars[0]).toEqual({ x: 0, width: 0 });
});

test("a sheet lacking the names shows those parts empty, no error", () => {
  const html = show(
    values({
      owl_total_gain: "missing",
      owl_xirr: "missing",
      owl_parts: "missing",
    }),
  );
  expect(html).toBe("");
});
