import { renderToString } from "preact-render-to-string";
import { expect, test } from "vitest";
import {
  fieldText,
  Holdings,
  keepsField,
  type PriceState,
  pressSave,
  settled,
  toggled,
  typedKept,
  typedOver,
} from "./HoldingList";
import type { Holding } from "./holdings";
import type { PriceDone } from "./typedPrice";
import type { Language } from "./words";

const holding = (code: string, more: Partial<Holding> = {}): Holding => ({
  code,
  name: `${code} name`,
  currency: "USD",
  value: 1_234_567,
  gain: 100_000,
  rate: 0.125,
  weight: 0.25,
  quantity: 3,
  average: 100,
  price: 120.5,
  today: 0.015,
  realised: -7000,
  income: 9000,
  noQuote: false,
  ...more,
});

const show = (
  holdings: Holding[],
  language: Language = "ko",
  opened?: string,
) =>
  renderToString(
    <Holdings
      language={language}
      base="KRW"
      holdings={holdings}
      {...(opened !== undefined && { opened })}
    />,
  );

test("a closed row says name, value, gain with its rate and weight, and nothing of the day", () => {
  const html = show([holding("AAA")]);
  expect(html).toContain("보유종목");
  expect(html).toContain("AAA name");
  expect(html).toContain("₩1,234,567");
  expect(html).toContain("+₩100,000");
  expect(html).toContain("+12.5%");
  expect(html).toContain("보유종목 중 25.0%");
  expect(html).not.toContain("오늘 등락");
  expect(html).not.toContain("+1.5%");
  expect(html).not.toContain("<dl");
});

test("an open row adds the six figures, the price and average cost named in the code's currency", () => {
  const html = show([holding("AAA")], "en", "AAA");
  for (const text of [
    "Quantity",
    "3",
    "Average cost",
    "$100.00 USD",
    "Price",
    "$120.50 USD",
    "Today",
    "+1.5%",
    "Realized gain",
    "-₩7,000",
    "Dividends and interest",
    "₩9,000",
  ]) {
    expect(html).toContain(text);
  }
  // The share of all holdings, cash left out: the label says so (#173).
  expect(html).toContain("25.0% of holdings");
});

test("only the open row shows its figures; a tap opens another and closes the same", () => {
  const rows = [holding("A"), holding("B")];
  expect(show(rows, "ko", "B").match(/<dl/g)).toHaveLength(1);
  expect(toggled(undefined, "A")).toBe("A");
  expect(toggled("A", "B")).toBe("B");
  expect(toggled("A", "A")).toBeUndefined();
});

test("a row with no quote is marked, in both languages", () => {
  const rows = [holding("N", { noQuote: true, price: 0 })];
  expect(show(rows, "ko")).toContain("시세 없음");
  expect(show(rows, "en")).toContain("No quote");
  expect(show([holding("A")])).not.toContain("시세 없음");
});

test("opened, a row with no quote shows its price as a dash, not the sheet's 0", () => {
  const html = show([holding("N", { noQuote: true, price: 0 })], "en", "N");
  expect(html).toContain("<dt>Price</dt><dd>–</dd>");
  expect(html).not.toContain("$0.00");
});

test("a typed price is marked and dated; without a day it is marked only", () => {
  const dated = holding("A", { manual: { day: 46000 } });
  expect(show([dated], "ko", "A")).toContain("수동 현재가 2025-12-09");
  expect(show([dated], "en", "A")).toContain("Manual price 2025-12-09");
  const undated = holding("A", { manual: {} });
  const html = show([undated], "en", "A");
  expect(html).toContain("Manual price");
  expect(html).not.toContain("Manual price 20");
  expect(show([holding("A")], "en", "A")).not.toContain("Manual price");
});

test("an empty cell is a dash, a written 0 is 0", () => {
  const html = show(
    [holding("A", { income: null, today: null, realised: 0, average: null })],
    "en",
    "A",
  );
  // Average cost, today and income have no value: three dashes.
  expect(html.match(/<dd>–<\/dd>/g)).toHaveLength(3);
  expect(html).toContain("₩0");
  const zero = show([holding("A", { income: 0 })], "en", "A");
  expect(zero).toContain("<dd>₩0</dd>");
});

test("a code in another currency is written with its code; none known gives the plain number", () => {
  const eur = show([holding("A", { currency: "EUR" })], "en", "A");
  expect(eur).toContain("100 EUR");
  const none = holding("A");
  delete none.currency;
  expect(show([none], "en", "A")).toContain("120.5");
});

test("a column changed moves its figure only", () => {
  const before = show([holding("A")], "en", "A");
  const after = show([holding("A", { quantity: 4 })], "en", "A");
  expect(after).toContain("<dd>4</dd>");
  expect(after.replace("<dd>4</dd>", "<dd>3</dd>")).toBe(before);
});

// One holding opened, with a way to save its typed price.
const priced = (h: Holding, language: Language = "en", start?: PriceState) =>
  renderToString(
    <Holdings
      language={language}
      base="KRW"
      holdings={[h]}
      opened={h.code}
      save={async () => ({ state: "saved" })}
      {...(start && { start })}
    />,
  );

test("the price field shows only with no quote or a typed price, under the price", () => {
  const none = holding("N", { noQuote: true, price: 0, currency: "KRW" });
  const html = priced(none, "ko");
  expect(html).toContain("수동 현재가 (KRW)");
  expect(html.indexOf("현재가</dt>")).toBeLessThan(html.indexOf("price-field"));
  expect(html.indexOf("price-field")).toBeLessThan(html.indexOf("오늘 등락"));
  // An empty value is drawn as a bare `value`.
  expect(html).not.toContain('value="');
  // A typed price starts in the field, in plain form.
  const typed = priced(holding("A", { manual: { day: 46000 }, price: 1500.5 }));
  expect(typed).toContain('value="1500.5"');
  expect(typed).toContain("Manual price (USD)");
  // Google's price: no field; nor while the sheet cannot be written.
  expect(priced(holding("A"))).not.toContain("price-field");
  expect(show([none], "en", "N")).not.toContain("price-field");
});

test("a text that is not a price is said, and Save cannot be pressed", () => {
  const h = holding("N", { noQuote: true, price: 0 });
  const word = priced(h, "ko", { text: "abc" });
  expect(word).toContain("숫자를 입력해 주세요.");
  expect(word).toMatch(/<button[^>]*disabled[^>]*>저장</);
  expect(priced(h, "en", { text: "0" })).toContain("Enter a number above 0.");
  expect(priced(h, "en", { text: "" })).not.toMatch(/<button[^>]*disabled/);
  expect(priced(h, "en", { text: "1", busy: true })).toContain("Saving…");
});

test("a price typed otherwise than its plain form says how it was read", () => {
  const h = holding("N", { noQuote: true, price: 0 });
  expect(priced(h, "ko", { text: "1,500" })).toContain("1500으로 읽음");
  expect(priced(h, "en", { text: "71000,5" })).toContain("Read as 71000.5");
  // Typed in plain form, or not a price: nothing is said of the reading.
  expect(priced(h, "en", { text: "1500" })).not.toContain("Read as");
  expect(priced(h, "en", { text: "abc" })).not.toContain("Read as");
});

test("an untouched field follows the sheet's price as read again; typed text stays", () => {
  const h = holding("A", { manual: { day: 46000 }, price: 120 });
  // Filled with 100, and the sheet read since with 120.
  expect(priced(h, "en", { text: "100", from: "100" })).toContain(
    'value="120"',
  );
  // Typed since: kept as typed, even where it matches the old price.
  expect(priced(h, "en", { text: "100" })).toContain('value="100"');
  expect(priced(h, "en", { text: "150" })).toContain('value="150"');
});

// A press of Save on `state`, the sheet's price as last read being `sheet`,
// the save answering `answer`: the state while saving, and the one after.
async function press(state: PriceState, sheet: string, answer: PriceDone) {
  const saving: PriceState[] = [];
  const asked: unknown[] = [];
  const after = await pressSave(
    state,
    sheet,
    "N",
    async (...args) => {
      asked.push(args);
      return answer;
    },
    (now) => saving.push(now),
  );
  return { after, saving, asked };
}

test("saved or cleared, the field shows what was saved, then the sheet's read", async () => {
  // A code with no quote: 71,000 typed and saved.
  const saved = await press({ text: "71,000" }, "", { state: "saved" });
  expect(saved.asked).toEqual([["N", 71000]]);
  expect(saved.saving).toEqual([{ text: "71,000", busy: true }]);
  // No blank before the read, and the read's price after it.
  expect(fieldText(saved.after, "")).toBe("71,000");
  expect(fieldText(saved.after, "71000")).toBe("71000");
  // Cleared: empty before the read and after it.
  const cleared = await press({ text: "" }, "180", { state: "cleared" });
  expect(cleared.asked).toEqual([["N", null]]);
  expect(fieldText(cleared.after, "180")).toBe("");
  expect(fieldText(cleared.after, "")).toBe("");
  // Untouched and saved as it was: the sheet's price throughout.
  const same = await press({ text: "180", from: "180" }, "180", {
    state: "saved",
  });
  expect(fieldText(same.after, "180")).toBe("180");
});

test("changed on the sheet, the field shows the price now", async () => {
  const { after } = await press({ text: "150" }, "120", {
    state: "changed",
    price: 200,
  });
  expect(fieldText(after, "120")).toBe("200");
  expect(fieldText(after, "200")).toBe("200");
});

test("an answer that wrote nothing, or may not have, keeps the text typed", async () => {
  const answers: PriceDone[] = [
    { state: "signedOut" },
    { state: "formula", cells: ["E5"] },
    { state: "full" },
    { state: "busy" },
    { state: "unreachable" },
    { state: "failed" },
    { state: "unsure" },
    { state: "saving" },
    { state: "badZone", zone: "Asia/Seuol" },
    { state: "other" },
  ];
  for (const answer of answers) {
    const { after } = await press({ text: "71,000" }, "", answer);
    expect(after).toEqual({ text: "71,000", said: answer });
    // Typed, it stays whatever the sheet reads after.
    expect(fieldText(after, "")).toBe("71,000");
    expect(fieldText(after, "180")).toBe("71,000");
  }
  // Drawn, the failed save's line sits under the text kept.
  const h = holding("N", { noQuote: true, price: 0, currency: "KRW" });
  const failed = await press({ text: "71000" }, "", { state: "failed" });
  const html = priced(h, "en", failed.after);
  expect(html).toContain('value="71000"');
  expect(html).toContain("Couldn't save.");
});

test("an untouched field still follows the sheet after a save that wrote nothing", async () => {
  // The sheet's 180, never typed over, pressed and refused.
  const { after } = await press({ text: "180", from: "180" }, "180", {
    state: "failed",
  });
  expect(fieldText(after, "180")).toBe("180");
  expect(fieldText(after, "200")).toBe("200");
});

test("a text that is not a price, or a save under way, sends nothing", async () => {
  for (const state of [
    { text: "abc" },
    { text: "0" },
    { text: "1", busy: true as const },
  ]) {
    const { after, asked } = await press(state, "", { state: "saved" });
    expect(asked).toEqual([]);
    expect(after).toBe(state);
  }
});

// A press of Save on `state`, with `texts` typed before the save answers: the
// field's state while it saves, and the one once it is over.
async function typedDuring(
  state: PriceState,
  sheet: string,
  texts: string[],
  answer: PriceDone,
) {
  let now = state;
  let during = state;
  const after = await pressSave(
    state,
    sheet,
    "N",
    async () => {
      for (const text of texts) now = typedOver(now, text);
      during = now;
      return answer;
    },
    (saving) => {
      now = saving;
    },
  );
  return { during, after: settled(now, fieldText(state, sheet), after) };
}

test("what is typed during a save stays, and Save waits for that save", async () => {
  const h = holding("N", { noQuote: true, price: 0, currency: "KRW" });
  const { during, after } = await typedDuring(
    { text: "71000" },
    "",
    ["7200", "72000"],
    { state: "saved" },
  );
  const saving = priced(h, "ko", during);
  expect(saving).toContain('value="72000"');
  expect(saving).toMatch(/<button[^>]*disabled[^>]*>저장 중…</);
  // 72000 is not saved yet: nothing says it is, and Save can be pressed.
  const over = priced(h, "ko", after);
  expect(over).toContain('value="72000"');
  expect(over).not.toContain("저장했습니다.");
  expect(over).toContain(">저장<");
  expect(over).not.toMatch(/<button[^>]*disabled/);
  // The read after the save does not replace it, and a sign-in keeps it.
  expect(fieldText(after, "71000")).toBe("72000");
  expect(typedKept("N", after)).toEqual({ code: "N", text: "72000" });
  // The same over a save that clears.
  const cleared = await typedDuring({ text: "" }, "180", ["190"], {
    state: "cleared",
  });
  expect(cleared.after).toEqual({ text: "190" });
});

test("a save that failed is said beside what was typed during it", async () => {
  const h = holding("N", { noQuote: true, price: 0, currency: "KRW" });
  const shown = async (text: string, answer: PriceDone) =>
    priced(
      h,
      "en",
      (await typedDuring({ text: "71000" }, "", [text], answer)).after,
    );
  const failed = await shown("72000", { state: "failed" });
  expect(failed).toContain('value="72000"');
  expect(failed).toContain("Couldn't save.");
  // Also where the text typed is not a price.
  const wrong = await shown("72x", { state: "failed" });
  expect(wrong).toContain("Enter a number.");
  expect(wrong).toContain("Couldn't save.");
  // Changed on the sheet: its price is said, and does not replace the text.
  const changed = await shown("72000", { state: "changed", price: 200 });
  expect(changed).toContain('value="72000"');
  expect(changed).toContain("Manual price now: 200 KRW");
  // Nothing typed and the sheet's own price no price: its one line, as before.
  const zero = await press({ text: "71000" }, "", {
    state: "changed",
    price: 0,
  });
  const alone = priced(h, "en", zero.after);
  expect(alone).toContain("Enter a number above 0.");
  expect(alone).not.toContain("Manual price now");
});

test("typed back to the text saved, the save ends as with nothing typed", async () => {
  const { after } = await typedDuring(
    { text: "71000" },
    "",
    ["7100", "71000"],
    { state: "saved" },
  );
  expect(after).toEqual({ text: "71000", from: "", said: { state: "saved" } });
});

test("what a save came to is said under the field", () => {
  const h = holding("N", { noQuote: true, price: 0, currency: "KRW" });
  const said = (done: PriceDone, language: Language = "ko") =>
    priced(h, language, { text: "", said: done });
  expect(said({ state: "saved" })).toContain("저장했습니다.");
  expect(said({ state: "cleared" }, "en")).toContain("Manual price cleared.");
  expect(said({ state: "changed", price: 71000 })).toContain(
    "시트에서 이 종목의 설정이 바뀌어 저장하지 않았습니다. 지금 수동 현재가: 71,000 KRW",
  );
  // The number and the currency's code, never its sign as well.
  expect(said({ state: "changed", price: 71000 })).not.toContain("₩71,000");
  expect(said({ state: "changed", price: 71000.5 }, "en")).toContain(
    "This code's settings changed on the sheet, so nothing was saved. Manual price now: 71,000.5 KRW",
  );
  expect(said({ state: "changed", price: null })).toContain(
    "지금 수동 현재가: 없음",
  );
  expect(said({ state: "formula", cells: ["E5"] }, "en")).toContain(
    "The sheet has a formula in this cell (E5), so nothing was saved.",
  );
  expect(said({ state: "full" })).toContain("빈 줄이 없어");
  expect(said({ state: "saving" }, "en")).toContain(
    "Another save is still running.",
  );
  expect(said({ state: "busy" })).toContain("Google 시트가 바쁩니다");
  expect(said({ state: "unsure" }, "en")).toContain(
    "Couldn't confirm it was saved. The sheet was read again.",
  );
  expect(said({ state: "badZone", zone: "Asia/Seuol" })).toContain(
    "시트의 시간대(Asia/Seuol)를 이 기기가 알지 못해 날짜를 정하지 못했고, 저장하지 않았습니다.",
  );
  expect(said({ state: "other" })).not.toContain('role="alert"');
  // Signed out, the text typed is promised kept over the sign-in (#375).
  expect(said({ state: "signedOut" })).toContain(
    "저장하려면 다시 로그인해 주세요. 입력한 값은 남겨 둡니다.",
  );
  expect(said({ state: "signedOut" }, "en")).toContain(
    "Sign in again to save. What you typed is kept.",
  );
});

// Back from a sign-in with a price typed for a holding (#375).
const back = (holdings: Holding[], code: string, language: Language = "en") =>
  renderToString(
    <Holdings
      language={language}
      base="KRW"
      holdings={holdings}
      save={async () => ({ state: "saved" })}
      restored={{ code, text: "1,500" }}
    />,
  );

test("a price kept over a sign-in opens its holding's row with the text as typed", () => {
  const rows = [holding("A"), holding("N", { noQuote: true, price: 0 })];
  const html = back(rows, "N");
  expect(html.match(/<dl/g)).toHaveLength(1);
  expect(html).toContain('id="price-N"');
  expect(html).toContain('value="1,500"');
  expect(html).toContain("Read as 1500");
  expect(html).toContain("Signed in again. Press Save to save it.");
  expect(back(rows, "N", "ko")).toContain(
    "다시 로그인했습니다. 저장을 눌러 주세요.",
  );
  // Its holding gone: nothing opens.
  expect(back(rows, "GONE")).not.toContain("<dl");
});

test("a price kept for a holding with a quote opens its field with the text (#445)", () => {
  const html = back([holding("A"), holding("N", { noQuote: true })], "A");
  expect(html.match(/<dl/g)).toHaveLength(1);
  expect(html).toContain('id="price-A"');
  expect(html).toContain('value="1,500"');
});

test("the field stays on a holding with a quote once an answer shows, a cleared price apart (#445)", () => {
  expect(keepsField({ text: "190" })).toBe(true);
  // Nothing saved because the settings changed; or saved, the read failed.
  expect(
    keepsField({ text: "", from: "", said: { state: "changed", price: null } }),
  ).toBe(true);
  expect(keepsField({ text: "190", from: "", said: { state: "saved" } })).toBe(
    true,
  );
  expect(keepsField({ text: "", from: "", said: { state: "cleared" } })).toBe(
    false,
  );
  expect(keepsField({ text: "", from: "" })).toBe(false);
});

test("the restored sentence goes at the next press of Save", async () => {
  const state: PriceState = { text: "1,500", restored: true };
  const after = await pressSave(
    state,
    "",
    "N",
    async () => ({ state: "busy" }),
    () => {},
  );
  expect(after.restored).toBeUndefined();
});

test("only text typed and not saved is kept over a sign-in", () => {
  expect(typedKept("N", { text: "1,500" })).toEqual({
    code: "N",
    text: "1,500",
  });
  // Kept after a save that wrote nothing: still the person's text.
  expect(
    typedKept("N", { text: "1,500", said: { state: "signedOut" } }),
  ).toEqual({ code: "N", text: "1,500" });
  // Saved, cleared, or set by the app: the sheet's, nothing to keep.
  expect(typedKept("N", { text: "1500", from: "" })).toBeUndefined();
  expect(typedKept("N", { text: "" })).toBeUndefined();
});

test("no holdings draw nothing; 200 draw 200 rows", () => {
  expect(show([])).toBe("");
  const rows = Array.from({ length: 200 }, (_, i) => holding(`C${i}`));
  expect(show(rows).match(/<li/g)).toHaveLength(200);
});
