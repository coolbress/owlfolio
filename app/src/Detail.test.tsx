import { renderToString } from "preact-render-to-string";
import { expect, test } from "vitest";
import { Detail, DetailHead } from "./Detail";
import { HOME_NAMES, readHome, type Values } from "./homeFigures";

const values = (more: Record<string, unknown> = {}) =>
  ({
    ...Object.fromEntries(HOME_NAMES.map((name) => [name, "missing"])),
    owl_base_currency: [["KRW"]],
    owl_first_day: [[46000]],
    ...more,
  }) as unknown as Values;

const show = (screen: "holdings" | "gains" | "watch", of: Values) =>
  renderToString(
    <Detail
      language="ko"
      screen={screen}
      figures={readHome(of)}
      sheet={{ retry: () => {}, url: "https://x" }}
    />,
  );

test("the head has a named back control beside the screen's title", () => {
  const html = renderToString(
    <DetailHead language="ko" screen="gains" back={() => {}} />,
  );
  expect(html).toContain('class="back" aria-label="뒤로"');
  expect(html).toContain("<h1>번 돈·배당</h1>");
});

test("each screen says what Home says of its section", () => {
  const sheet = values({
    owl_net_deposits: [[10_000_000]],
    owl_total_gain: [[2_345_678]],
    owl_signals: [["a", 1, "경고 하나."]],
    owl_warning: [["시세를 못 가져왔습니다."]],
  });
  expect(show("gains", sheet)).toContain("+2,345,678");
  // Decided 2026-12-16: the gains screen does not show the money put in.
  expect(show("gains", sheet)).not.toContain("10,000,000");
  expect(show("watch", sheet)).toContain("주의 1");
  expect(show("watch", sheet)).toContain("<li>경고 하나.</li>");
  expect(show("watch", sheet)).not.toContain("2,345,678");
  // The data warning is over every screen's figures.
  expect(show("holdings", sheet)).toContain("시세를 못 가져왔습니다.");
});

test("the holdings screen has the count by its title and the class shares", () => {
  const head = renderToString(
    <DetailHead language="ko" screen="holdings" count={10} back={() => {}} />,
  );
  expect(head).toContain('<h1>보유 종목<span class="count"> 10</span></h1>');
  const html = show(
    "holdings",
    values({
      owl_total_assets: [[100]],
      owl_class_shares: [
        ["해외주식", 0.838],
        ["현금", 0.162],
      ],
    }),
  );
  expect(html).toContain("<span>해외주식</span><b>83.8%</b>");
  expect(html).toContain("<span>현금</span><b>16.2%</b>");
  expect(html).toContain("총자산의 몫");
});

test("cash below 0 is in the legend and not in the bar", () => {
  const html = show(
    "holdings",
    values({
      owl_total_assets: [[100]],
      owl_class_shares: [
        ["해외주식", 1.1],
        ["현금", -0.1],
      ],
    }),
  );
  expect(html).toContain("<span>현금</span><b>-10.0%</b>");
  // One part in the bar and one square beside its name.
  expect(html.match(/share-0/g)).toHaveLength(2);
  expect(html).not.toContain("share-1");
});

test("an older sheet without the names leaves a screen empty, no error", () => {
  for (const screen of ["holdings", "gains", "watch"] as const) {
    expect(show(screen, values())).toBe("");
  }
});
