import { expect, test } from "vitest";
import { plainForm, readAs, readNumber } from "./trade";

test.each([
  ["1,300,000.50", 1300000.5],
  ["1.300.000,50", 1300000.5],
  ["2,5", 2.5],
  ["1,500", 1500],
  ["1.500", 1.5],
  ["2.345", 2.345],
  ["1.300.000", 1300000],
  ["0,500", 0.5],
  ["1234,567", 1234.567],
  [" 12 ", 12],
  [".5", 0.5],
])("%s is read as %s", (text, value) => {
  expect(readNumber(text)).toBe(value);
});

test.each(["", "abc", "1,2,3", "1.2.3", "1,300.5,0", "5,", "1e5", "--1", "."])(
  "%j is not a number",
  (text) => expect(readNumber(text)).toBeUndefined(),
);

test("a minus sign is read only when it is allowed", () => {
  expect(readNumber("-2", true)).toBe(-2);
  expect(readNumber("-1,500", true)).toBe(-1500);
  expect(readNumber("-2")).toBeUndefined();
});

test("the plain form has no thousands mark, a point for the decimal, no exponent", () => {
  expect(plainForm(1300000.5)).toBe("1300000.5");
  expect(plainForm(0.0000001)).toBe("0.0000001");
  expect(plainForm(1e21)).toBe("1000000000000000000000");
});

test.each([
  ["1,500", "1500"],
  ["1.500", "1.5"],
  ["2,5", "2.5"],
  ["1,300,000.50", "1300000.5"],
  ["1.300.000,50", "1300000.5"],
])("%s shows it was read as %s", (text, plain) => {
  expect(readAs(text)).toBe(plain);
});

test.each(["2.5", "1500", "0.25"])(
  "%s was read as typed, so nothing is shown",
  (text) => {
    expect(readAs(text)).toBeUndefined();
  },
);

test("nothing is shown for a text that is not a number", () => {
  expect(readAs("abc")).toBeUndefined();
});
