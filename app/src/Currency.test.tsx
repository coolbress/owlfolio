// What the base-currency screen shows. What it offers and does is in
// bases.test.ts.
import { renderToString } from "preact-render-to-string";
import { expect, test, vi } from "vitest";
import type { CurrencyView, Unmade } from "./bases";
import { Currency } from "./Currency";
import type { Base } from "./format";
import type { Language } from "./words";

type Ready = Extract<CurrencyView, { state: "ready" }>;

const ready = (more: Partial<Ready> = {}): Ready => ({
  state: "ready",
  bases: ["KRW", "USD"],
  zone: "Asia/Seoul",
  making: false,
  pick: vi.fn(),
  ...more,
});

// The page's text with apostrophes as written.
const html = (view: CurrencyView, language: Language = "ko") =>
  renderToString(<Currency language={language} view={view} />).replaceAll(
    "&#39;",
    "'",
  );

const confirmButton = (page: string) =>
  /<button type="button" class="confirm"[^>]*>/.exec(page)?.[0];

const KO = [
  "<p>합계를 어느 통화로 볼까요?</p>",
  "<p>나중에 바꿀 수 없습니다.</p>",
  "유로와 엔은 아직 고를 수 없습니다. 달러로 시작한 시트는 계속 달러입니다.",
  "<p>시트 언어: 한국어</p>",
  "<p>시간대: Asia/Seoul</p>",
  "시트 만들기</button>",
  "<span>대한민국 원</span>",
];
const EN = [
  "<p>Which currency should totals be in?</p>",
  "<p>It can't be changed later.</p>",
  "The euro and the yen aren't offered yet. A sheet started in dollars stays in dollars.",
  "<p>Sheet language: English</p>",
  "<p>Time zone: Asia/Seoul</p>",
  "Create sheet</button>",
  "<span>South Korean Won</span>",
];

test.each([
  ["ko", KO],
  ["en", EN],
] as const)("the %s screen's sentences and plain lines", (language, lines) => {
  const page = html(ready(), language);
  for (const line of lines) expect(page).toContain(line);
  // The warnings are read before there is anything to tap.
  expect(page.indexOf(lines[2] ?? "")).toBeLessThan(page.indexOf("<button"));
  // The choices and the confirm button are the only controls.
  expect(page.match(/<(button|input|select)/g)).toHaveLength(3);
});

test("each choice has its sign, name and code, the chosen one marked", () => {
  const page = html(
    ready({ bases: ["KRW", "EUR" as Base], chosen: "EUR" as Base }),
  );
  expect(page).toContain(
    'aria-pressed="false"><b aria-hidden="true">₩</b><span>대한민국 원</span><small>KRW</small>',
  );
  expect(page).toContain(
    'aria-pressed="true"><b aria-hidden="true">€</b><span>유로</span><small>EUR</small>',
  );
});

test.each(["EUR", "JPY"])("with %s offered, it is not denied", (base) => {
  const page = html(ready({ bases: ["KRW", base as Base] }));
  expect(page).not.toContain("아직 고를 수 없습니다");
  expect(page).toContain("나중에 바꿀 수 없습니다.");
});

test("the button is usable only when there is something to confirm", () => {
  expect(confirmButton(html(ready()))).toContain("disabled");
  const chosen = ready({ chosen: "KRW", confirm: () => {} });
  expect(confirmButton(html(chosen))).not.toContain("disabled");
});

test("while the sheet is made, nothing can be tapped", () => {
  const page = html(ready({ chosen: "KRW", making: true }));
  expect(page.match(/<button[^>]*disabled/g)).toHaveLength(3);
});

test.each([
  ["ko", "find", "이미 만든 시트를 찾는 중…"],
  ["ko", "download", "템플릿을 받는 중…"],
  ["ko", "upload", "Drive에 시트를 만드는 중…"],
  ["ko", "check", "시트를 확인하는 중…"],
  ["en", "find", "Looking for a sheet already made…"],
  ["en", "upload", "Creating the sheet in Drive…"],
] as const)(
  "in %s the %s step is one line under the button",
  (language, step, line) => {
    const page = html(ready({ chosen: "KRW", making: true, step }), language);
    expect(page).toContain(`<p role="status" class="making">${line}</p>`);
    expect(page.indexOf(line)).toBeGreaterThan(page.indexOf('class="confirm"'));
    expect(page).not.toContain('role="alert"');
  },
);

test("before a tap, nothing is said under the button", () => {
  const page = html(ready({ chosen: "KRW", confirm: () => {} }));
  expect(page).not.toContain('role="status"');
  expect(page).not.toContain('role="alert"');
});

const RETRY = '<button type="button">다시 시도</button>';
const unmade = (u: Unmade, retry = false, language: Language = "ko") =>
  html(
    ready({ chosen: "KRW", unmade: u, ...(retry && { retry: () => {} }) }),
    language,
  );

test.each<[Unmade, string]>([
  [
    { state: "failed", step: "upload", offline: true },
    "연결이 끊겨 시트를 만들지 못했습니다. 연결을 확인하고 다시 시도해 주세요.",
  ],
  [{ state: "failed", step: "find" }, "Drive를 찾아보지 못했습니다."],
  [{ state: "failed", step: "download" }, "템플릿을 받지 못했습니다."],
  [{ state: "failed", step: "upload" }, "Drive에 시트를 만들지 못했습니다."],
  [{ state: "failed", step: "check" }, "만든 시트를 확인하지 못했습니다."],
  [
    { state: "busy" },
    "지금 Google 시트가 바쁩니다. 잠시 뒤 다시 시도해 주세요.",
  ],
  [
    { state: "several", count: 3 },
    "Drive에 이 앱이 만든 시트가 3개 있어 어느 것도 열지 않았습니다. 시트는 바꾸지 않았습니다.",
  ],
])("%o is said under the button, with a retry", (u, line) => {
  expect(unmade(u, true)).toContain(
    `<p role="alert" class="problem">${line} ${RETRY}</p>`,
  );
});

test.each<[Unmade, string]>([
  [
    { state: "update" },
    "시트 템플릿과 이 앱의 버전이 다릅니다. 앱을 업데이트해 주세요.",
  ],
  [
    {
      state: "mismatch",
      id: "s1",
      differ: [{ name: "owl_base_currency", sheet: "USD", app: "KRW" }],
    },
    "Drive에 있는 owlfolio 시트는 기준 통화가 USD이고, 고른 것은 KRW입니다. 시트는 바꾸지 않았습니다.",
  ],
  [
    {
      state: "mismatch",
      id: "s1",
      differ: [
        { name: "owl_language", sheet: "en", app: "ko" },
        { name: "owl_base_currency", sheet: "USD", app: "KRW" },
      ],
    },
    "Drive에 있는 owlfolio 시트는 언어가 English이고, 지금 언어는 한국어입니다. Drive에 있는 owlfolio 시트는 기준 통화가 USD이고, 고른 것은 KRW입니다. 시트는 바꾸지 않았습니다.",
  ],
  [
    {
      state: "mismatch",
      id: "s1",
      differ: [{ name: "owl_contract_version", sheet: 7, app: 8 }],
    },
    "이 시트는 버전 7이고, 이 앱은 버전 8을 읽습니다. 시트는 바꾸지 않았습니다.",
  ],
  [
    {
      state: "mismatch",
      id: "s1",
      differ: [{ name: "owl_contract_version", sheet: null, app: 8 }],
    },
    "이 시트에는 owlfolio 버전이 없습니다. 이 앱에서는 새 시트를 만들어 주세요. 이 시트는 바꾸지 않았습니다.",
  ],
])("%o is said with no retry", (u, line) => {
  expect(unmade(u)).toContain(`<p role="alert" class="problem">${line}</p>`);
});

test.each([
  ["download", "Downloading the template…"],
  ["check", "Checking the sheet…"],
] as const)("in English the %s step's line", (step, line) => {
  const page = html(ready({ chosen: "KRW", making: true, step }), "en");
  expect(page).toContain(`<p role="status" class="making">${line}</p>`);
});

const RETRY_EN = '<button type="button">Try again</button>';

test.each<[Unmade, string, boolean]>([
  [
    { state: "failed", step: "upload", offline: true },
    "The connection dropped, so the sheet wasn't made. Check it and try again.",
    true,
  ],
  [{ state: "failed", step: "find" }, "Couldn't search your Drive.", true],
  [
    { state: "failed", step: "download" },
    "Couldn't download the template.",
    true,
  ],
  [
    { state: "failed", step: "upload" },
    "Couldn't create the sheet in Drive.",
    true,
  ],
  [{ state: "failed", step: "check" }, "Couldn't check the new sheet.", true],
  [
    { state: "several", count: 2 },
    "Your Drive has 2 sheets made by this app, so none was opened. No sheet was changed.",
    true,
  ],
  [
    { state: "update" },
    "The sheet template and this app are of different versions. Please update the app.",
    false,
  ],
])("in English %o is said", (u, line, retry) => {
  const tail = retry ? ` ${RETRY_EN}` : "";
  expect(unmade(u, retry, "en")).toContain(
    `<p role="alert" class="problem">${line}${tail}</p>`,
  );
});

test("in English a sheet of another base names both", () => {
  const u: Unmade = {
    state: "mismatch",
    id: "s1",
    differ: [{ name: "owl_base_currency", sheet: "USD", app: "KRW" }],
  };
  expect(unmade(u, false, "en")).toContain(
    "The owlfolio sheet in your Drive is in USD; you chose KRW. The sheet was not changed.",
  );
});

test.each([
  [
    "ko",
    "Drive에 있는 owlfolio 시트는 언어가 빈 칸이고, 지금 언어는 한국어입니다. Drive에 있는 owlfolio 시트는 기준 통화가 빈 칸이고, 고른 것은 KRW입니다. 시트는 바꾸지 않았습니다.",
  ],
  [
    "en",
    "The owlfolio sheet in your Drive is in (empty); this app is in 한국어. The owlfolio sheet in your Drive is in (empty); you chose KRW. The sheet was not changed.",
  ],
] as const)("in %s an empty cell is named as one", (language, line) => {
  const u: Unmade = {
    state: "mismatch",
    id: "s1",
    differ: [
      { name: "owl_language", sheet: null, app: "ko" },
      { name: "owl_base_currency", sheet: null, app: "KRW" },
    ],
  };
  expect(unmade(u, false, language)).toContain(line);
});

test("an ended sign-in asks for one, with the sign-in button", () => {
  const page = renderToString(
    <Currency
      language="ko"
      view={ready({ chosen: "KRW", unmade: { state: "signedOut" } })}
      signIn={() => {}}
    />,
  );
  expect(page).toContain(
    '<p role="alert" class="problem">다시 로그인해 주세요. <button type="button">Google로 로그인</button></p>',
  );
});

test.each([
  ["ko", "통화 목록을 불러오지 못했습니다.", "다시 시도"],
  ["en", "Couldn't load the currencies.", "Try again"],
] as const)("a failed read in %s says so", (language, sentence, retry) => {
  expect(html({ state: "failed", retry: () => {} }, language)).toBe(
    `<p role="alert">${sentence}</p><button type="button">${retry}</button>`,
  );
});

test("while the index is read, only the heading shows", () => {
  expect(html({ state: "loading" })).toBe("");
});
