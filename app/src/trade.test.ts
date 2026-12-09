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

test("a text that would not be held as typed is not a number", () => {
  // Too long for a double: no Infinity, no silent rounding, no "read as 0".
  for (const text of [
    "9".repeat(400),
    "12345678901234567890123",
    "0.1234567890123456789",
    "0.0000000000000000000001",
  ]) {
    expect(readNumber(text)).toBeUndefined();
    expect(readAs(text)).toBeUndefined();
  }
  expect(readNumber("123456789012345")).toBe(123456789012345);
  expect(readNumber("0.00000000000000000001")).toBe(1e-20);
});

test("a space inside a number is not dropped, and a zero is never -0", () => {
  expect(readNumber("1 500")).toBeUndefined();
  expect(readNumber("- 2", true)).toBeUndefined();
  expect(Object.is(readNumber("-0", true), 0)).toBe(true);
  expect(readNumber("0.500.000")).toBeUndefined();
  expect(readAs("-1,500", true)).toBe("-1500");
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
