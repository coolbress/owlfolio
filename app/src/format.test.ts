import { afterEach, expect, test, vi } from "vitest";
import {
  type CalendarDate,
  dateFromDay,
  dayFromDate,
  formatDate,
  formatMoney,
  formatNumber,
  formatPercent,
} from "./format";

afterEach(() => vi.unstubAllEnvs());

test.each(["ko", "en"] as const)("money in the base, shown in %s", (lang) => {
  expect(formatMoney(1234567.5, "KRW", lang)).toBe("₩1,234,568");
  expect(formatMoney(1234.5, "USD", lang)).toBe("$1,234.50");
  expect(formatMoney(-5000, "KRW", lang)).toBe("-₩5,000");
  // Rounds away to nothing: no minus sign is left on a zero.
  expect(formatMoney(-0.4, "KRW", lang)).toBe("₩0");
});

test.each(["ko", "en"] as const)(
  "a fraction as a percentage, in %s",
  (lang) => {
    expect(formatPercent(0.125, lang)).toBe("12.5%");
    expect(formatPercent(0.125, lang, true)).toBe("+12.5%");
    expect(formatPercent(-0.02, lang, true)).toBe("-2.0%");
    expect(formatPercent(0, lang, true)).toBe("0.0%");
  },
);

test.each(["ko", "en"] as const)("a number, shown in %s", (lang) => {
  expect(formatNumber(1234567, lang)).toBe("1,234,567");
  // A small quantity is not rounded away, and a sum's float tail is not shown.
  expect(formatNumber(0.00012345, lang)).toBe("0.00012345");
  expect(formatNumber(0.1 + 0.2, lang)).toBe("0.3");
});

test("the helpers return text and leave their input as it was", () => {
  const input = { amount: 1234.5678, date: { year: 2026, month: 1, day: 15 } };
  const before = structuredClone(input);
  expect(typeof formatMoney(input.amount, "KRW", "ko")).toBe("string");
  expect(typeof formatNumber(input.amount, "en")).toBe("string");
  dayFromDate(input.date);
  expect(input).toEqual(before);
});

// UTC+14 and UTC-11: a helper that read the device's clock would be a day off in
// one of them. The offset is checked so a zone that did not take fails the test.
test.each([
  ["Pacific/Kiritimati", -840],
  ["Pacific/Pago_Pago", 660],
])("day 46037 is 2026-01-15 both ways in %s", (zone, offset) => {
  vi.stubEnv("TZ", zone);
  expect(new Date(2026, 0, 15).getTimezoneOffset()).toBe(offset);
  const date: CalendarDate = { year: 2026, month: 1, day: 15 };
  expect(dateFromDay(46037)).toEqual(date);
  expect(dayFromDate(date)).toBe(46037);
  expect(formatDate(46037)).toBe("2026-01-15");
});

test("a time of day typed into the sheet does not move the date", () => {
  expect(formatDate(46037.99)).toBe("2026-01-15");
});
