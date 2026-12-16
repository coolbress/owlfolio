import { readFileSync } from "node:fs";
import { renderToString } from "preact-render-to-string";
import { expect, test } from "vitest";
import { App } from "./App";
import type { Screen } from "./frame";
import { type Language, words } from "./words";

function page(screen: Screen, language: Language = "ko", update?: () => void) {
  return renderToString(
    <App
      language={language}
      screen={screen}
      go={() => {}}
      choose={() => {}}
      signIn={() => {}}
      signOut={() => {}}
      {...(update && { update })}
    />,
  );
}

// The text of each button, without its icon; the add button has only a name.
function buttons(html: string): string[] {
  return [...html.matchAll(/<button([^>]*)>(.*?)<\/button>/g)].map(
    ([, attributes = "", inside = ""]) => {
      const named = /aria-label="([^"]*)"/.exec(attributes)?.[1];
      // The words are what follows the icon, if there is one.
      const text = named ?? inside.slice(inside.lastIndexOf(">") + 1);
      return attributes.includes('aria-current="page"') ? `[${text}]` : text;
    },
  );
}

// A screen's heading and buttons, in the order the page has them.
test.each<[Screen, string, string[]]>([
  ["start", "owlfolio", ["한국어", "English", "Google로 로그인"]],
  ["currency", "기준 통화", []],
  ["version", "시트 버전이 다릅니다", []],
  ["home", "홈", ["설정", "[홈]", "거래 추가", "거래"]],
  ["trades", "거래", ["설정", "홈", "거래 추가", "[거래]"]],
  [
    "settings",
    "설정",
    [
      "[설정]",
      "기기 설정 따르기",
      "한국어",
      "English",
      "로그아웃",
      "홈",
      "거래 추가",
      "거래",
    ],
  ],
  ["add", "거래 추가", []],
])("the %s screen", (screen, heading, shown) => {
  const html = page(screen);
  expect(html).toContain(`<h1>${heading}</h1>`);
  expect(buttons(html)).toEqual(shown);
  expect(html.includes("<nav>")).toBe(/설정/.test(shown.join()));
});

test("the same screens in English", () => {
  expect(buttons(page("start", "en"))).toEqual([
    "한국어",
    "English",
    "Sign in with Google",
  ]);
  expect(page("start", "en")).toContain('aria-pressed="true">English<');
  expect(page("currency", "en")).toContain("<h1>Base currency</h1>");
  expect(page("version", "en")).toContain("<h1>Different sheet version</h1>");
  expect(page("add", "en")).toContain("<h1>Add trade</h1>");
  expect(buttons(page("home", "en"))).toEqual([
    "Settings",
    "[Home]",
    "Add trade",
    "Trades",
  ]);
});

// #502: the bar is Home, Add trade in the middle in cream, Trades; the settings
// are behind the gear at the top, which is the current one on that screen.
test("the bar's middle cell adds a trade and the gear opens the settings", () => {
  const home = page("home");
  // The row holds the logo and, at its end, the gear (#502); with no sheet
  // read there is no time and no read-again button yet.
  expect(home).toMatch(
    /<header class="top"><span class="logo">owl<b>folio<\/b><\/span><button[^>]*class="gear"/,
  );
  expect(home).toContain('<main class="home"><h1>홈</h1>');
  expect(home).toMatch(
    /<nav>.*홈<\/button><button[^>]*class="bar-add"[^>]*>.*거래 추가<\/button><button[^>]*>.*거래<\/button><\/nav>/,
  );
  expect(home).not.toContain('class="add"');
  expect(page("settings")).toMatch(/class="gear"[^>]*aria-current="page"/);
  // The add trade form has no bar and no gear.
  expect(page("add")).not.toContain("<nav>");
  expect(page("add")).not.toContain('class="gear"');
  expect(page("add")).not.toContain('<header class="top">');
  // The gear and the three cells are each a button (a 48px target by the rule
  // for every button), in the header and the bar only.
  const around = (tag: string) =>
    page("home").match(new RegExp(`<${tag}[^>]*>.*?</${tag}>`))?.[0] ?? "";
  expect(around("header").match(/<button/g)).toHaveLength(1);
  expect(around("nav").match(/<button/g)).toHaveLength(3);
});

test("a screen takes its words from the shown language's table", () => {
  const { home } = words.ko;
  words.ko.home = "from the Korean table";
  try {
    expect(page("home")).toContain("<h1>from the Korean table</h1>");
    expect(page("home", "en")).toContain("<h1>Home</h1>");
  } finally {
    words.ko.home = home;
  }
});

test("an icon says nothing to a screen reader: the words name the control", () => {
  const icons = page("home").match(/<svg[^>]*>/g) ?? [];
  expect(icons).toHaveLength(4);
  for (const icon of icons) expect(icon).toContain('aria-hidden="true"');
});

test("the Trades screen lists the sheet's trades; Home does not", () => {
  const values = {
    owl_base_currency: [["KRW"]],
    owl_trades: [[46000, null, "ISA", null, "매수", "005930", null, 10, 700]],
  };
  const at = (screen: Screen) =>
    renderToString(
      <App
        language="en"
        screen={screen}
        go={() => {}}
        choose={() => {}}
        signIn={() => {}}
        signOut={() => {}}
        sheet={{ values, retry: () => {} }}
      />,
    );
  expect(at("trades")).toContain("005930");
  expect(at("trades")).toContain("Newest first");
  expect(at("home")).not.toContain("005930");
  // Under an open trade the list stays, unseen, to be returned to as it was.
  expect(at("trades")).not.toContain("<div hidden>");
  expect(at("edit")).toContain('<div hidden><div class="sorting">');
});

test("trades sharing an ID are said on every screen of the sheet, not elsewhere", () => {
  const copied = [46000, null, "ISA", "tAAAAAAA1", "매수", "005930", null, 1];
  const values = { owl_trades: [copied, copied] };
  const at = (screen: Screen) =>
    renderToString(
      <App
        language="en"
        screen={screen}
        go={() => {}}
        choose={() => {}}
        signIn={() => {}}
        signOut={() => {}}
        sheet={{ values, retry: () => {} }}
      />,
    );
  const said = '<p role="status" class="quiet">2 trades share one ID';
  for (const screen of ["home", "add", "trades", "settings"] as const) {
    expect(at(screen)).toContain(said);
  }
  expect(at("start")).not.toContain(said);
  // A copy the split could not give a new ID is said in its place (#373).
  const unsplit = [{ index: 1, id: "TAAAAAAA1", row: 6 }];
  const shown = renderToString(
    <App
      language="en"
      screen="trades"
      go={() => {}}
      choose={() => {}}
      signOut={() => {}}
      sheet={{ values, retry: () => {}, unsplit }}
    />,
  );
  expect(shown).not.toContain(said);
  expect(shown).toContain("input sheet row 6 (2025-12-09 Buy 005930)");
});

test("a trade saved with nothing to say is announced under the heading", () => {
  const shown = (language: Language) =>
    renderToString(
      <App
        language={language}
        screen="trades"
        go={() => {}}
        choose={() => {}}
        signOut={() => {}}
        saved
      />,
    );
  expect(shown("ko")).toContain(
    '<h1>거래</h1><p role="status" class="saved">저장했습니다.</p>',
  );
  expect(shown("en")).toContain(
    '<h1>Trades</h1><p role="status" class="saved">Saved.</p>',
  );
  expect(page("trades")).not.toContain("저장했습니다.");
  // In sight wherever the list is scrolled to.
  const css = readFileSync(new URL("./style.css", import.meta.url), "utf8");
  expect(css).toMatch(/^\.saved \{\s+position: sticky;\s+top: 0;/m);
});

test("a waiting version is announced under the heading, with a button", () => {
  const update = () => {};
  expect(page("start", "ko", update)).toContain(
    '<h1>owlfolio</h1><p role="status">새 버전이 준비됐습니다. <button type="button">업데이트</button></p>',
  );
  expect(page("trades", "en", update)).toContain(
    '<h1>Trades</h1><p role="status">A new version is ready. <button type="button">Update</button></p>',
  );
});
