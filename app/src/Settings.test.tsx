import { renderToString } from "preact-render-to-string";
import { expect, test } from "vitest";
import contract from "../contract.json" with { type: "json" };
import { Settings } from "./Settings";
import type { Value } from "./sheets";
import { type Language, words } from "./words";

const SHEET = {
  url: "https://docs.google.com/spreadsheets/d/sheet-1/edit",
  values: {
    owl_contract_version: [[contract.version]],
    owl_base_currency: [["KRW"]],
    owl_language: [["ko"]],
  } as Record<string, Value[][] | "missing">,
};

function page(
  props: Partial<Parameters<typeof Settings>[0]> = {},
  language: Language = "en",
) {
  return renderToString(
    <Settings
      language={language}
      choose={() => {}}
      signOut={() => {}}
      build="40163e2"
      {...props}
    />,
  );
}

test("the app's language offers the device, Korean and English, the choice pressed", () => {
  const none = page();
  expect(none).toContain(words.en.settingsFollow);
  expect(none).toContain(">한국어<");
  expect(none).toContain(">English<");
  // Nothing chosen: following the device is the one pressed.
  expect(none.match(/aria-pressed="true"/g)).toHaveLength(1);
  expect(none).toMatch(
    new RegExp(`aria-pressed="true"[^>]*>${words.en.settingsFollow}<`),
  );
  const korean = page({ choice: "ko" });
  expect(korean).toMatch(/aria-pressed="true"[^>]*>한국어</);
  expect(korean.match(/aria-pressed="true"/g)).toHaveLength(1);
});

test("the signed-in address is shown when known, and sign out is a button", () => {
  expect(page({ account: "one@example.com" })).toContain("one@example.com");
  expect(page()).not.toContain("@");
  expect(page()).toContain(`>${words.en.signOut}<`);
  expect(page({}, "ko")).toContain(`>${words.ko.signOut}<`);
});

test("the sheet's link opens it, and its base currency and language are plain lines", () => {
  const html = page({ sheet: SHEET });
  expect(html).toContain(`href="${SHEET.url}"`);
  expect(html).toContain(words.en.homeOpenSheet);
  expect(html).toContain(`${words.en.currency}`);
  expect(html).toContain("KRW");
  // The sheet's language is its own, named in its own words.
  expect(html).toContain(`${words.en.settingsSheetLanguage}`);
  expect(html).toContain(words.ko.languageName);
  // Neither can change, so neither has a control.
  expect(html).not.toMatch(/<(select|input|textarea)/);
});

test("without a read sheet, no sheet lines are drawn", () => {
  const html = page();
  expect(html).not.toContain(words.en.homeOpenSheet);
  expect(html).not.toContain("KRW");
});

test("the notice names Google's quote data, its delay and that it is not advice, in both languages", () => {
  expect(page()).toContain("GOOGLEFINANCE");
  expect(page()).toContain("20 minutes");
  expect(page()).toContain("not advice");
  const ko = page({}, "ko");
  expect(ko).toContain("GOOGLEFINANCE");
  expect(ko).toContain("20분");
  expect(ko).toContain("투자 조언이 아닙니다");
});

test("the build, the contract version the app reads and the sheet's are shown together", () => {
  const html = page({ sheet: SHEET });
  expect(html).toContain("40163e2");
  expect(html).toContain(
    words.en.settingsVersions(contract.version, contract.version),
  );
  // A sheet not read yet has no version to show beside the app's.
  expect(page()).toContain(words.en.settingsVersions(contract.version));
});
