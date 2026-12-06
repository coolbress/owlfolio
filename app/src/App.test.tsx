import { renderToString } from "preact-render-to-string";
import { expect, test } from "vitest";
import { App } from "./App";

test("the page shows the app's name", () => {
  expect(renderToString(<App />)).toBe("<h1>owlfolio</h1>");
});
