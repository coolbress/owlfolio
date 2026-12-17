import { renderToString } from "preact-render-to-string";
import { expect, test } from "vitest";
import { barsFrom, GainsScreen } from "./GainsScreen";
import { GAINS_NAMES, HOME_NAMES, readHome, type Values } from "./homeFigures";
import { meet } from "./MonthsChart";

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

test("the caption under the yearly return is the sheet's own, else the fixed line (#541)", () => {
  const given = show(
    values({ owl_xirr_note: [["1년 미만: 연환산하지 않음"]] }),
  );
  expect(given).toContain("1년 미만: 연환산하지 않음");
  expect(given).not.toContain("1년 미만이면 연환산하지 않은 값");
  const later = show(values({ owl_xirr_note: [["입출금 시점 반영"]] }));
  expect(later).toContain("입출금 시점 반영");
  expect(later).not.toContain("1년 미만이면 연환산하지 않은 값");
  // The sheet gives no value there (empty): the fixed line stays.
  expect(show(values({ owl_xirr_note: [[null]] }))).toContain(
    "1년 미만이면 연환산하지 않은 값",
  );
});

test("money in is the sheet's amount, with its rate and how it is counted", () => {
  const put = (more: Record<string, unknown> = {}) =>
    show(
      values({
        owl_net_deposits: [[10_000_000]],
        owl_track_cash: [["yes"]],
        ...more,
      }),
    );
  expect(put()).toContain("넣은 돈 10,000,000 대비 +23.5%");
  expect(put()).toContain("입금 - 출금");
  expect(put({ owl_track_cash: [["no"]] })).toContain("매수 - 매도 - 배당");
  const en = renderToString(
    <GainsScreen
      language="en"
      figures={readHome(
        values({
          owl_net_deposits: [[10_000_000]],
          owl_track_cash: [["yes"]],
        }),
      )}
    />,
  );
  expect(en).toContain("+23.5% on 10,000,000 put in");
  expect(en).toContain("Deposits - withdrawals");
  // No rate, as on money in of 0 or less: the amount still shows.
  const none = put({ owl_net_deposits: [[-500]], owl_return_rate: [[null]] });
  expect(none).toContain(">넣은 돈 -500<");
  expect(put({ owl_net_deposits: [[null]] })).toContain("넣은 돈 – 대비");
});

test("each part's amount and the sheet's share of it, then the total", () => {
  const html = show(values());
  expect(html).toContain("%는 번 돈에서의 몫");
  for (const said of ["+2,545,678", "108.5%", "-200,000", "-8.5%"]) {
    expect(html).toContain(said);
  }
  // The sheet's labels, and a gain's bar Up and a loss's Down.
  expect(html).toContain("평가손익");
  expect(html).toContain('class="up"');
  expect(html).toContain('class="down"');
  // A part with no value is a dash, not 0.
  const empty = show(values({ owl_parts: [["라벨", null, null]] }));
  expect(empty).toContain("<span>–</span>");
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

// Twelve months ending in December, with these incomes.
const months = (incomes: unknown[]) =>
  incomes.map((income, i) => [
    `2026-${String(i + 1).padStart(2, "0")}`,
    0,
    0,
    income,
  ]);
const columns = (incomes: unknown[]) =>
  show(values({ owl_months: months(incomes) }));
const amounts = (html: string) =>
  [...html.matchAll(/class="month-amount" y="([^"]+)"[^>]*>([^<]*)</g)].map(
    ([, y, said]) => [said, Number(y)],
  );

test("the largest month and this month carry the sheet's amounts, no scale", () => {
  const html = columns([0, 100, 9_000, 0, 0, 0, 0, 0, 0, 0, 0, 4_500]);
  expect(html).toContain("달별 배당·이자 (₩)");
  expect(html.match(/<rect/g)).toHaveLength(12 + 2);
  expect(amounts(html).map(([said]) => said)).toEqual(["9,000", "4,500"]);
  expect(html.match(/<line/g)).toHaveLength(2 + 1);
  for (const name of ["1월", "3월", "6월", "9월", "12월"]) {
    expect(html).toContain(`>${name}</text>`);
  }
});

test("one month that is both is said once", () => {
  const once = columns([...Array(11).fill(0), 700]);
  expect(amounts(once)).toEqual([["700", 32]]);
});

// The widths come from the drawn text, which no test here has.
test("amounts meet by how far they reach, however many columns apart", () => {
  const now = { left: 198, right: 321 };
  expect(meet({ left: 90, right: 212 }, now)).toBe(true);
  expect(meet({ left: 90, right: 180 }, now)).toBe(false);
  expect(meet(undefined, now)).toBe(false);
});

test("a month that is no number from 1 to 12 is left unnamed", () => {
  const rows = months(Array(11).fill(0).concat(5)).map((row, i) =>
    i === 0 ? ["12/1/2026", ...row.slice(1)] : row,
  );
  const html = show(values({ owl_months: rows }));
  expect(html.match(/class="month-name"/g)).toHaveLength(4);
});

test("a month below 0 has no column, and this month's amount is still said", () => {
  const html = columns([...Array(10).fill(0), 300, -50]);
  expect(amounts(html).map(([said]) => said)).toEqual(["300", "-50"]);
  expect(html).toMatch(/class="month-now"[^>]*height="0"/);
});

test("twelve zeros, no number and no name are told apart", () => {
  const zeros = columns(Array(12).fill(0));
  expect(zeros).toContain("최근 12개월 배당·이자 없음");
  const unread = columns(Array(12).fill("#REF!"));
  expect(unread).toContain('class="gain-months-none">값 없음<');
  expect(unread).not.toContain("배당·이자 없음");
  const older = show(values({ owl_div_ttm: [[45_678]] }));
  expect(older).toContain("12개월 45,678");
  expect(older).not.toContain("gain-months-none");
  expect(older).not.toContain("month-amount");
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
