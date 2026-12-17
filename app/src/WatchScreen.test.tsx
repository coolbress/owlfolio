import { renderToString } from "preact-render-to-string";
import { expect, test } from "vitest";
import { HOME_NAMES, readHome, type Values } from "./homeFigures";
import { WatchScreen } from "./WatchScreen";

const values = (more: Record<string, unknown> = {}) =>
  ({
    ...Object.fromEntries(HOME_NAMES.map((name) => [name, "missing"])),
    owl_base_currency: [["KRW"]],
    owl_first_day: [[46000]],
    ...more,
  }) as unknown as Values;

const show = (of: Values) =>
  renderToString(<WatchScreen language="ko" figures={readHome(of)} />);

const signals = [
  ["집중", 2, "첫째."],
  // The words say otherwise; the code is what is read.
  ["목표 비중", 1, "양호한 듯한 둘째."],
  ["현금", 3, "셋째."],
  ["환율", "1", "코드가 글자인 넷째."],
  ["배당", 2, "다섯째."],
  ["낙폭", 1, "여섯째."],
];

test("lines go by code: warn, note, good, then none, the sheet's order", () => {
  const html = show(values({ owl_signals: signals }));
  const said = [...html.matchAll(/<b>[^<]*<\/b> ([^<]*)<\/p>/g)];
  expect(said.map(([, sentence]) => sentence)).toEqual([
    "양호한 듯한 둘째.",
    "여섯째.",
    "첫째.",
    "다섯째.",
    "셋째.",
    "코드가 글자인 넷째.",
  ]);
});

test("the three counts are of the tags drawn, the sixth line among them", () => {
  const of = values({ owl_signals: signals });
  const html = show(of);
  for (const [word, tone, count] of [
    ["주의", "warn", 2],
    ["참고", "note", 2],
    ["양호", "good", 1],
  ] as const) {
    expect(html).toContain(`<span>${word} ${count}</span>`);
    expect(html.split(`watch-tag ${tone}`)).toHaveLength(count + 1);
  }
  expect(readHome(of).rows.warns).toBe(2);
});

test("an older sheet's empty or uncoded sixth line is not counted", () => {
  for (const sixth of [
    ["", "", ""],
    ["낙폭", "", "아직 없습니다."],
  ]) {
    const of = values({ owl_signals: [["집중", 1, "첫째."], sixth] });
    expect(readHome(of).rows.warns).toBe(1);
    expect(show(of)).toContain("<span>주의 1</span>");
  }
});

test("the map is Home's, under the day's change as the sheet gives it", () => {
  const map = {
    owl_holdings: [],
    owl_class_shares: [["현금", 1]],
  };
  const html = show(values({ ...map, owl_today_change: [[43_500]] }));
  expect(html).toContain("오늘의 지도 (₩)");
  expect(html).toContain("오늘 +43,500");
  expect(html).toContain("chart-map");
  expect(show(values(map))).not.toContain("watch-today");
});

test("a sheet lacking the names leaves those parts out, no error", () => {
  expect(show(values())).toBe("");
});
