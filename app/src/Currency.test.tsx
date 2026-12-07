// What the base-currency screen shows. What it offers and does is in
// bases.test.ts.
import { renderToString } from "preact-render-to-string";
import { expect, test, vi } from "vitest";
import type { CurrencyView } from "./bases";
import { Currency } from "./Currency";
import type { Base } from "./format";
import type { Language } from "./words";

type Ready = Extract<CurrencyView, { state: "ready" }>;

const ready = (more: Partial<Ready> = {}): Ready => ({
  state: "ready",
  bases: ["KRW", "USD"],
  zone: "Asia/Seoul",
  making: false,
  notReady: false,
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

test("with no creation yet, the screen says it is not ready", () => {
  expect(html(ready())).not.toContain('role="status"');
  expect(html(ready({ notReady: true }))).toContain(
    '<p role="status">시트 만들기는 아직 준비 중입니다.</p>',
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
