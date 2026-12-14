import { readFileSync } from "node:fs";
import { renderToString } from "preact-render-to-string";
import { expect, test } from "vitest";
import contract from "../contract.json" with { type: "json" };
import type { RatesView } from "./rateSwitch";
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

const rates = (more: Partial<RatesView> = {}): RatesView => ({
  on: true,
  set: () => {},
  ...more,
});

test("the saved-rates line says what the app writes and that it is on unless turned off, in both languages", () => {
  for (const language of ["en", "ko"] as const) {
    const html = page({ rates: rates() }, language);
    expect(html).toContain(words[language].settingsRates);
    expect(html).toContain(words[language].settingsRatesLine);
  }
  expect(words.en.settingsRatesLine).toMatch(/exchange rates/);
  expect(words.en.settingsRatesLine).toMatch(/unless/);
  expect(words.ko.settingsRatesLine).toMatch(/환율/);
  // Without the line's data (a read not made yet) the section is not drawn.
  expect(page()).not.toContain(words.en.settingsRates);
});

test("the switch shows the sheet's value", () => {
  const on = page({ rates: rates({ on: true }) });
  expect(on).toMatch(/role="switch"[^>]*aria-checked="true"/);
  expect(on).toContain(`>${words.en.settingsRatesOn}<`);
  const off = page({ rates: rates({ on: false }) });
  expect(off).toMatch(/role="switch"[^>]*aria-checked="false"/);
  expect(off).toContain(`>${words.en.settingsRatesOff}<`);
});

test("without the switch's name it shows on, cannot be changed, and one line says why", () => {
  for (const language of ["en", "ko"] as const) {
    const html = page({ rates: rates({ missing: true }) }, language);
    expect(html).toMatch(/role="switch"[^>]*aria-checked="true"[^>]*disabled/);
    expect(html).toContain(words[language].settingsRatesMissing);
  }
  expect(page({ rates: rates() })).not.toContain(words.en.settingsRatesMissing);
});

test("a failed write, or a cell changed since the read, is one sentence beside the sheet's value", () => {
  for (const said of ["failed", "changed"] as const) {
    for (const language of ["en", "ko"] as const) {
      const html = page({ rates: rates({ on: true, said }) }, language);
      const sentence =
        words[language][
          said === "failed" ? "settingsRatesFailed" : "settingsRatesChanged"
        ];
      expect(html).toContain(sentence);
      expect(html.split(sentence)).toHaveLength(2);
    }
  }
  expect(page({ rates: rates() })).not.toContain(words.en.settingsRatesFailed);
});

// The first element of the tree that is the switch.
type Node = { type?: unknown; props?: Record<string, unknown> };
function findSwitch(node: unknown): Node | undefined {
  if (Array.isArray(node)) return node.map(findSwitch).find(Boolean);
  if (!node || typeof node !== "object") return undefined;
  const { type, props } = node as Node;
  if (type === "button" && props?.role === "switch") return node as Node;
  return findSwitch(props?.children);
}

// The declarations of the rule whose selectors include `selector`.
function ruleOf(css: string, selector: string) {
  const bare = css.replace(/\/\*[\s\S]*?\*\//g, "");
  return [...bare.matchAll(/([^{}]+)\{([^}]*)\}/g)]
    .filter(([, selectors = ""]) =>
      selectors.split(",").some((each) => each.trim() === selector),
    )
    .map(([, , body = ""]) => body.replace(/\s+/g, " ").trim());
}

test("decided 2026-12-13: the switch on looks as the app language's pressed button does, and off as any button", () => {
  const css = readFileSync(new URL("./style.css", import.meta.url), "utf8");
  const pressed = ruleOf(
    css,
    '.languages button[aria-pressed="true"]:not(:disabled)',
  );
  expect(pressed).toEqual(["border-color: #ffe2b0; color: #ffe2b0;"]);
  // On: the very same rule, so the two cannot drift apart.
  expect(
    ruleOf(css, 'button[role="switch"][aria-checked="true"]:not(:disabled)'),
  ).toEqual(pressed);
  // Off: no rule of its own, and its base rule is the language button's, so it
  // is the unpressed one.
  expect(ruleOf(css, 'button[role="switch"][aria-checked="false"]')).toEqual(
    [],
  );
  expect(ruleOf(css, 'button[role="switch"]')).toEqual(
    ruleOf(css, ".languages button"),
  );
});

test("the switch is turned by a press, to the other value", () => {
  const pressed: boolean[] = [];
  for (const on of [true, false]) {
    const tree = Settings({
      language: "en",
      choose: () => {},
      signOut: () => {},
      build: "x",
      rates: rates({ on, set: (next) => pressed.push(next) }),
    });
    const press = findSwitch(tree)?.props?.onClick;
    // The tree holds the switch, and it is pressable.
    expect(press).toBeTypeOf("function");
    (press as () => void)();
  }
  expect(pressed).toEqual([false, true]);
});
