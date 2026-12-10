import { expect, test } from "vitest";
import { KINDS, shownFields } from "./trade";
import { helpOf, labelOf, problemText, tradeWords } from "./tradeWords";
import { words } from "./words";

const LANGUAGES = ["en", "ko"] as const;
const { en, ko } = tradeWords;

test("the form's words are in the app's table, in both languages", () => {
  for (const language of LANGUAGES) {
    expect(words[language].trade).toBe(tradeWords[language]);
  }
});

test("a currency exchange names its two currencies by what they were", () => {
  expect(labelOf(ko, "code", "fx_buy")).toBe("산 외화");
  expect(labelOf(ko, "currency", "fx_buy")).toBe("낸 통화");
  expect(labelOf(ko, "code", "fx_sell")).toBe("판 외화");
  expect(labelOf(ko, "currency", "fx_sell")).toBe("받은 통화");
  expect(labelOf(en, "currency", "fx_buy")).toBe("Currency paid");
  // Other types, and the fields an exchange does not rename, keep the column's.
  expect(labelOf(ko, "code", "buy")).toBe("종목·외화");
  expect(labelOf(ko, "amount", "fx_buy")).toBe("금액");
  expect(labelOf(ko, "date", "fx_buy")).toBe("날짜");
});

test("every currency field says that blank is the base currency", () => {
  for (const language of LANGUAGES) {
    const say = tradeWords[language];
    for (const kind of KINDS.filter((k) =>
      shownFields(k).includes("currency"),
    )) {
      expect(helpOf(say, kind, "currency")).toBe(say.blankIsBase);
    }
  }
});

test("a number read is told with the plain form, and the particle follows it", () => {
  expect(en.readAs("1500")).toBe("Read as 1500");
  expect(ko.readAs("1500")).toBe("1500으로 읽음");
  expect(ko.readAs("2.5")).toBe("2.5로 읽음");
  expect(ko.readAs("3")).toBe("3으로 읽음");
  expect(ko.readAs("-5")).toBe("-5로 읽음");
});

test("an empty required field names itself; a bad number says so", () => {
  expect(problemText(ko, "deposit", "amount", "empty")).toBe(
    "금액을 입력해 주세요.",
  );
  expect(problemText(en, "buy", "quantity", "empty")).toBe("Enter a quantity.");
  expect(problemText(en, "fx_buy", "code", "empty")).toBe(
    "Enter the currency bought.",
  );
  expect(problemText(ko, "fx_sell", "code", "empty")).toBe(
    "판 외화를 입력해 주세요.",
  );
  expect(problemText(ko, undefined, "kind", "empty")).toBe(
    "구분을 골라 주세요.",
  );
  expect(problemText(ko, "buy", "quantity", "notNumber")).toBe(
    "숫자를 입력해 주세요.",
  );
  // The fees and the currency are never required: asking is a mistake.
  expect(() => problemText(en, "buy", "fee", "empty")).toThrow();
  // A date with nothing readable in it is asked for again, not "a number".
  expect(problemText(en, "buy", "date", "notNumber")).toBe("Enter a date.");
});
