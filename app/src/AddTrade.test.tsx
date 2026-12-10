import { renderToString } from "preact-render-to-string";
import { afterEach, expect, test, vi } from "vitest";
import { AddTrade } from "./AddTrade";
import { App } from "./App";
import type { Values } from "./homeFigures";
import type { SheetShown } from "./SheetLines";

const EN =
  "Deposit|Withdrawal|Buy|Sell|Dividend|Interest|Buy currency|Sell currency|Split".split(
    "|",
  );
const rows = (...cells: string[]) => cells.map((cell) => [cell]);
const values = (extra: Values = {}): Values => ({
  owl_kinds: rows(...EN),
  owl_accounts: rows("Brokerage"),
  owl_currency_list: rows("KRW", "USD"),
  ...extra,
});
const sheet = (shown: Partial<SheetShown> = {}): SheetShown => ({
  values: values(),
  retry() {},
  ...shown,
});
const draw = (shown: SheetShown, sheetZone?: string) =>
  renderToString(
    <AddTrade language="en" sheet={shown} sheetZone={sheetZone} />,
  );

afterEach(() => vi.useRealTimers());

test("a sheet that lists the types gets the form, none of its own words", () => {
  const html = draw(sheet());
  expect(html).toContain('id="trade-kind"');
  expect(html).toContain(">Buy currency</option>");
  expect(html).not.toContain("read the sheet.");
});

test("a sheet with no type the app knows gets no form, and a retry", () => {
  for (const bad of [
    values({ owl_kinds: "missing" }),
    values({ owl_kinds: [] }),
    values({ owl_kinds: rows("Fee", "Transfer") }),
  ]) {
    const html = draw(sheet({ values: bad }));
    expect(html).not.toContain("trade-kind");
    expect(html).toContain('role="alert"');
    expect(html).toContain("read the sheet.");
    expect(html).toContain(">Try again</button>");
  }
});

test("the save button shows only when the sheet can be written", () => {
  expect(draw(sheet())).not.toContain(">Save</button>");
  const save = async () => ({ state: "notPlaced" }) as const;
  expect(draw(sheet({ save }))).toContain(">Save</button>");
});

test("a back off unsaved input asks above the form, to discard or keep editing", () => {
  const asking = { leave() {}, stay() {} };
  expect(draw(sheet())).not.toContain("Leave and discard it?");
  const html = draw(sheet({ asking }));
  expect(html).toContain(
    `<p role="alert" class="problem">This trade isn't saved. Leave and discard it? ` +
      '<button type="button">Discard and leave</button> ' +
      '<button type="button">Keep editing</button></p>',
  );
  expect(html.indexOf("Leave and discard")).toBeLessThan(
    html.indexOf('id="trade-kind"'),
  );
  expect(
    renderToString(<AddTrade language="ko" sheet={sheet({ asking })} />),
  ).toContain(
    "저장하지 않은 거래가 있습니다. 버리고 나갈까요? " +
      '<button type="button">버리고 나가기</button> ' +
      '<button type="button">계속 적기</button>',
  );
});

test("a missing account or currency list does not stop the form", () => {
  const html = draw(
    sheet({
      values: values({ owl_accounts: "missing", owl_currency_list: [] }),
    }),
  );
  expect(html).toContain('id="trade-kind"');
});

test("nothing is drawn before a read, or while the sheet says what failed", () => {
  expect(draw({ retry() {} })).toBe("");
  expect(
    draw(sheet({ values: values({ owl_kinds: [] }), problem: "failed" })),
  ).toBe("");
  // Earlier values that were good do not bring the form back after a failure.
  expect(draw(sheet({ problem: "failed" }))).toBe("");
});

test("a read refused for sign-in keeps the form, so nothing typed is lost (#177)", () => {
  expect(draw(sheet({ problem: "signedOut" }))).toContain('id="trade-kind"');
  expect(draw({ retry() {}, problem: "signedOut" })).toBe("");
});

test("input kept over a sign-in starts the form, every field as typed, and says so", () => {
  const restored = {
    draft: {
      kind: "buy" as const,
      date: 46000,
      account: "Brokerage",
      code: "005930",
      currency: "KRW",
      quantity: "2,5",
      amount: "1000",
      fee: "3",
      note: "half typed",
    },
    dateTouched: true,
  };
  const html = draw(
    sheet({ restored, save: async () => ({ state: "notPlaced" }) }),
  );
  expect(html).toContain(
    '<p role="status">Signed in again. Press Save to save it.</p>',
  );
  for (const value of [
    "005930",
    "2,5",
    "1000",
    "3",
    "half typed",
    "2025-12-09",
  ]) {
    expect(html).toContain(`value="${value}"`);
  }
  expect(draw(sheet())).not.toContain("Signed in again.");
});

test("the date starts at the phone's own today and shows the sheet's once known", () => {
  vi.useFakeTimers();
  vi.setSystemTime(new Date("2026-12-10T12:00:00Z"));
  const date = (html: string) =>
    /id="trade-date"[^>]*value="([^"]*)"/.exec(html)?.[1];
  const phone = date(draw(sheet()));
  expect(phone).toMatch(/^2026-12-1[01]$/);
  expect(date(draw(sheet(), "Pacific/Kiritimati"))).toBe("2026-12-11");
  expect(date(draw(sheet(), "Pacific/Pago_Pago"))).toBe("2026-12-10");
});

test("the add screen draws the form under its heading", () => {
  const html = renderToString(
    <App
      language="en"
      screen="add"
      go={() => {}}
      choose={() => {}}
      signIn={() => {}}
      signOut={() => {}}
      sheet={sheet()}
    />,
  );
  expect(html).toContain("<h1>Add trade</h1>");
  expect(html).toContain('id="trade-kind"');
  expect(html).not.toContain("<nav>");
});
