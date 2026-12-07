import { renderToString } from "preact-render-to-string";
import { expect, test } from "vitest";
import { App } from "./App";
import { words } from "./words";

test("the page takes the app's name from the shown language's table", () => {
  const { name } = words.ko;
  words.ko.name = "from the Korean table";
  try {
    expect(renderToString(<App language="ko" />)).toBe(
      "<h1>from the Korean table</h1>",
    );
    expect(renderToString(<App language="en" />)).toBe("<h1>owlfolio</h1>");
  } finally {
    words.ko.name = name;
  }
});
