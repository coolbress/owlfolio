import { expect, test } from "vitest";
import { signed } from "./homeFigures";

test.each([
  [0.4, "KRW", "₩0"],
  [1e-12, "KRW", "₩0"],
  [-0.4, "KRW", "₩0"],
  [0.004, "USD", "$0.00"],
  [0, "USD", "$0.00"],
  // The smallest shown, and a base with no fixed decimals, keep their plus.
  [0.5, "KRW", "+₩1"],
  [0.005, "USD", "+$0.01"],
  [0.4, "EUR", "+0.4 EUR"],
])("a gain of %d %s is written %s: no sign on a zero", (n, base, shown) => {
  expect(signed(n, base, "ko")).toBe(shown);
  expect(signed(n, base, "en")).toBe(shown);
});
