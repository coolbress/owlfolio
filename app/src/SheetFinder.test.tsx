import { renderToString } from "preact-render-to-string";
import { expect, test } from "vitest";
import { SheetFinder } from "./SheetFinder";

const retry = () => {};

test("while the search runs, it says so and offers nothing to press", () => {
  const html = renderToString(
    <SheetFinder language="ko" view={{ state: "finding" }} />,
  );
  expect(html).toBe('<p role="status">내 시트를 찾는 중…</p>');
});

test("two sheets are listed, each by its name and the date it last changed, and nothing else is offered", () => {
  const html = renderToString(
    <SheetFinder
      language="ko"
      view={{
        state: "pick",
        sheets: [
          { id: "a", name: "owlfolio", changed: "2026-11-02T08:00:00Z" },
          // Changed today: its date is still shown.
          { id: "b", name: "trying", changed: new Date().toISOString() },
        ],
        pick: () => {},
      }}
    />,
  );
  expect(html).toContain("어느 시트를 열까요?");
  const cards = html.match(/<button[^>]*>.*?<\/button>/g) ?? [];
  expect(cards).toHaveLength(2);
  expect(cards[0]).toMatch(
    /<span>owlfolio<\/span><small>마지막 수정 2026-11-0\d \d\d:\d\d<\/small>/,
  );
  expect(cards[1]).toMatch(
    /<span>trying<\/span><small>마지막 수정 \d{4}-\d\d-\d\d \d\d:\d\d<\/small>/,
  );
});

test("a search with no answer says the connection dropped, with a retry", () => {
  const html = renderToString(
    <SheetFinder
      language="ko"
      view={{ state: "failed", offline: true, retry }}
    />,
  );
  expect(html).toBe(
    '<p role="alert" class="problem">연결이 끊겨 시트를 찾지 못했습니다. 연결을 확인하고 다시 시도해 주세요. <button type="button">다시 시도</button></p>',
  );
});

test("an ended sign-in while searching asks for a sign-in, with no retry", () => {
  const html = renderToString(
    <SheetFinder
      language="ko"
      view={{ state: "signedOut", retry }}
      signIn={() => {}}
    />,
  );
  expect(html).toContain("다시 로그인해 주세요.");
  expect(html.match(/<button/g)).toHaveLength(1);
  expect(html).toContain("Google로 로그인</button>");
});

test.each([
  [{ state: "busy" as const }, "Google Sheets is busy."],
  [{ state: "failed" as const }, "Couldn't search your Drive."],
])("a search that ended %o says why, with a retry", (said, sentence) => {
  const html = renderToString(
    <SheetFinder language="en" view={{ ...said, retry }} />,
  );
  expect(html).toContain(sentence);
  expect(html).toContain('<button type="button">Try again</button>');
});

test("a sheet whose last change is not known is listed by its name alone", () => {
  const html = renderToString(
    <SheetFinder
      language="en"
      view={{
        state: "pick",
        sheets: [
          { id: "a", name: "owlfolio", changed: "" },
          { id: "b", name: "trying", changed: "2026-12-09T18:30:00Z" },
        ],
        pick: () => {},
      }}
    />,
  );
  expect(html).toContain("<span>owlfolio</span></button>");
  expect(html.match(/Changed \d{4}-\d\d-\d\d \d\d:\d\d/g)).toHaveLength(1);
});
