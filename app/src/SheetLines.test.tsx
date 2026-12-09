import { renderToString } from "preact-render-to-string";
import { expect, test } from "vitest";
import type { Problem } from "./reading";
import { OtherVersion, SheetLines } from "./SheetLines";
import { type Language, words } from "./words";

// The version read in Korean: 영, 일, 이, 삼, 사, 오, 육, 칠, 팔, 구, 십, 백, 천.
test.each([
  [0, "을"],
  [1, "을"],
  [2, "를"],
  [3, "을"],
  [4, "를"],
  [5, "를"],
  [6, "을"],
  [7, "을"],
  [8, "을"],
  [9, "를"],
  [10, "을"],
  [12, "를"],
  [100, "을"],
  [1000, "을"],
])("버전 %i takes %s", (app, particle) => {
  expect(words.ko.versions(99, app)).toBe(
    `이 시트는 버전 99이고, 이 앱은 버전 ${app}${particle} 읽습니다.`,
  );
});

const lines = (
  problem?: Problem,
  more: { just?: true; pulling?: true } = {},
  language: Language = "ko",
) =>
  renderToString(
    <SheetLines
      language={language}
      sheet={{ ...(problem && { problem }), ...more, retry: () => {} }}
      signIn={() => {}}
    />,
  );

test.each([
  [
    "busy",
    '<p role="alert" class="problem">지금 Google 시트가 바쁩니다. 잠시 뒤 다시 시도해 주세요. <button type="button">다시 시도</button></p>',
  ],
  [
    "failed",
    '<p role="alert" class="problem">시트를 읽지 못했습니다. <button type="button">다시 시도</button></p>',
  ],
  [
    "unreachable",
    '<p role="alert" class="problem">이 시트를 열 수 없습니다. 지워졌거나 이 앱의 접근 권한이 없어졌습니다.</p>',
  ],
  [
    "signedOut",
    '<p role="alert" class="problem">다시 로그인해 주세요. <button type="button">Google로 로그인</button></p>',
  ],
] as const)("%s says why, and what can be done", (problem, html) => {
  expect(lines(problem)).toBe(html);
});

test("in English too", () => {
  expect(lines("busy", {}, "en")).toContain(
    "Google Sheets is busy. Please try again in a moment.",
  );
  expect(lines("unreachable", {}, "en")).toContain(
    "This sheet can't be opened. It was deleted, or this app's access was removed.",
  );
  expect(lines(undefined, { just: true }, "en")).toContain("Just refreshed.");
});

test("a retry cannot be pressed again while its read is under way", () => {
  expect(lines("failed", { pulling: true })).toContain(
    '<button type="button" disabled aria-busy="true">',
  );
});

test("a pull just after a read says so; nothing to say is nothing", () => {
  expect(lines(undefined, { just: true })).toBe(
    '<p role="status" class="quiet">방금 새로 읽었습니다.</p>',
  );
  expect(lines()).toBe("");
  // Home says it by its own button instead.
  const sheet = { just: true as const, retry: () => {} };
  const home = <SheetLines language="ko" sheet={sheet} byButton />;
  expect(renderToString(home)).toBe("");
});

const other = (sheet: number | undefined, app: number, language: Language) =>
  renderToString(
    <OtherVersion
      language={language}
      other={{ ...(sheet !== undefined && { sheet }), app }}
    />,
  );

test.each([
  [
    9,
    8,
    "ko",
    "<p>이 시트는 버전 9이고, 이 앱은 버전 8을 읽습니다.</p><p>앱을 업데이트하면 열 수 있습니다.</p>",
  ],
  [
    7,
    9,
    "ko",
    "<p>이 시트는 버전 7이고, 이 앱은 버전 9를 읽습니다.</p><p>이 앱에서는 새 시트를 만들어 주세요. 이 시트는 바꾸지 않았습니다.</p>",
  ],
  [
    9,
    8,
    "en",
    "<p>This sheet is version 9; this app reads version 8.</p><p>Update the app to open it.</p>",
  ],
  [
    7,
    8,
    "en",
    "<p>This sheet is version 7; this app reads version 8.</p><p>Make a new sheet to use this app. This sheet was not changed.</p>",
  ],
  [
    undefined,
    8,
    "ko",
    "<p>이 시트에는 owlfolio 버전이 없습니다. 이 앱에서는 새 시트를 만들어 주세요. 이 시트는 바꾸지 않았습니다.</p>",
  ],
  [
    undefined,
    8,
    "en",
    "<p>This sheet has no owlfolio version. Make a new sheet to use this app. This sheet was not changed.</p>",
  ],
] as const)(
  "sheet %s, app %i (%s): both numbers and what to do",
  (sheet, app, language, html) => {
    expect(other(sheet, app, language)).toBe(html);
  },
);
