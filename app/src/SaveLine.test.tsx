import { readFileSync } from "node:fs";
import { renderToString } from "preact-render-to-string";
import { expect, test } from "vitest";
import { SaveLine } from "./SaveLine";
import type { Saving } from "./saveForm";
import type { Done } from "./saveTrade";

const draw = (saving: Saving, language: "en" | "ko" = "en") =>
  renderToString(
    <SaveLine language={language} saving={saving} press={() => {}} />,
  );
const after = (done: Done) => draw({ busy: false, done });

test("the button cannot be pressed while a save runs", () => {
  expect(draw({ busy: false })).toBe(
    '<div class="save"><button type="button" class="button-primary">Save</button></div>',
  );
  expect(draw({ busy: true })).toContain("disabled");
});

test("the sheet's sentence shows as written: a problem for 1, a note for 2, plain without codes", () => {
  const sentence = "보유보다 많은 외화를 출금합니다";
  const saved = (level: "problem" | "note" | "plain") =>
    after({ state: "saved", id: "t1", said: { text: sentence, level } });
  expect(saved("problem")).toContain(
    `<p role="alert" class="problem">${sentence}</p>`,
  );
  expect(saved("note")).toContain(
    `<p role="status" class="quiet">${sentence}</p>`,
  );
  expect(saved("plain")).toContain(`<p role="status">${sentence}</p>`);
  expect(saved("note")).toContain("Saved.");
});

test("after a sentence, the trade can be saved changed or kept as is", () => {
  const spoken: Done = {
    state: "saved",
    id: "t1",
    said: { text: "x", level: "note" },
  };
  const html = (language: "en" | "ko") =>
    renderToString(
      <SaveLine
        language={language}
        saving={{ busy: false, done: spoken }}
        press={() => {}}
        keep={() => {}}
      />,
    );
  expect(html("en")).toContain(
    '<button type="button" class="button-primary">Save changes</button> <button type="button">Keep as is</button>',
  );
  expect(html("ko")).toContain(">고쳐서 저장</button>");
  expect(html("ko")).toContain(">그대로 두기</button>");
  expect(html("en")).not.toContain(">Save</button>");
  // Without a way to leave, only the save is offered.
  expect(after(spoken)).not.toContain("Keep as is");
});

test("a saved trade with no sentence says saved, and an unread check says so", () => {
  expect(after({ state: "saved", id: "t1" })).toBe(
    '<p role="status">Saved.</p><div class="save"><button type="button" class="button-primary">Save</button></div>',
  );
  expect(after({ state: "saved", id: "t1", unchecked: true })).toContain(
    "Saved. Couldn't read the sheet's check of it.",
  );
});

test("a save that did not land says why and offers a retry", () => {
  const cases: [Done, string][] = [
    [{ state: "again", why: "failed", id: "t1" }, "Couldn't save."],
    [{ state: "again", why: "lost" }, "Couldn't save."],
    [{ state: "again", why: "busy" }, "Google Sheets is busy."],
    [{ state: "notPlaced" }, "could not be extended"],
    [
      { state: "kept", id: "t1" },
      "The first values are saved; your changes were not written.",
    ],
    [{ state: "other", sheet: 1, app: 2 }, "Couldn't save."],
  ];
  for (const [done, sentence] of cases) {
    const html = after(done);
    expect(html).toContain('<p role="alert" class="problem">');
    expect(html).toContain(sentence);
    expect(html).toContain(">Try again</button>");
  }
  expect(draw({ busy: false, done: { state: "notPlaced" } }, "ko")).toContain(
    "시트를 늘리지 못해",
  );
});

test("a save refused for sign-in offers signing in again, not a retry (#177)", () => {
  const saving = { busy: false, done: { state: "again", why: "signedOut" } };
  const html = (language: "en" | "ko", signIn?: () => void) =>
    renderToString(
      <SaveLine
        language={language}
        saving={saving as Saving}
        press={() => {}}
        signIn={signIn}
      />,
    );
  expect(html("ko", () => {})).toBe(
    '<p role="alert" class="problem">저장하려면 다시 로그인해 주세요. 입력한 내용은 그대로 있습니다.</p>' +
      '<div class="save"><button type="button" class="button-primary">다시 로그인</button></div>',
  );
  expect(html("en", () => {})).toContain(">Sign in again</button>");
  expect(html("en")).not.toContain("Try again");
  // With no client ID it cannot be pressed, as on the start screen.
  expect(html("en")).toContain("disabled");
});

// #446: a layout cannot be measured here, so the three settings that put Save
// in view over the keyboard, and the question's buttons in one row, are read.
const read = (file: string) =>
  readFileSync(new URL(file, import.meta.url), "utf8");
const rule = (css: string, selector: string) =>
  new RegExp(`^${selector.replace(".", "\\.")} \\{([^}]*)\\}`, "m").exec(
    css,
  )?.[1];

test("the keyboard shrinks the page, and Save stays at the foot of what is in view", () => {
  expect(read("../index.html")).toContain("interactive-widget=resizes-content");
  const css = read("./style.css");
  expect(rule(css, ".save")).toContain("position: sticky");
  expect(rule(css, ".save")).toContain("bottom: 0");
});

test("a question's two buttons share one row and stay at least 48px high", () => {
  const css = read("./style.css");
  expect(rule(css, ".pair")).toContain("display: flex");
  expect(rule(css, ".pair button")).toContain("flex: 1");
  // The height comes from the rule for every button, which the row leaves be.
  expect(css).toMatch(
    /:where\(button, input, select\) \{[^}]*min-height: 48px/,
  );
  expect(rule(css, ".pair button")).not.toContain("height");
});
