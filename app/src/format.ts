// How numbers, money and dates are written on the screen. Each returns text:
// what was read from the sheet stays as it was.
import type { Language } from "./words";

const LOCALE: Record<Language, string> = { ko: "ko-KR", en: "en-US" };

// The bases the app offers (#3), with the decimals the sheet shows each in.
const DECIMALS = { KRW: 0, USD: 2 };

export type Base = keyof typeof DECIMALS;

// Money in the base, with its sign in both languages: ₩1,234,568, $1,234.50.
export function formatMoney(
  amount: number,
  base: Base,
  language: Language,
): string {
  return new Intl.NumberFormat(LOCALE[language], {
    style: "currency",
    currency: base,
    currencyDisplay: "narrowSymbol",
    minimumFractionDigits: DECIMALS[base],
    maximumFractionDigits: DECIMALS[base],
    signDisplay: "negative",
  }).format(amount);
}

// A currency's sign and name, for any code the template index lists.
export function currencySign(code: string, language: Language): string {
  const parts = new Intl.NumberFormat(LOCALE[language], {
    style: "currency",
    currency: code,
    currencyDisplay: "narrowSymbol",
  }).formatToParts(0);
  return parts.find((part) => part.type === "currency")?.value ?? code;
}

export function currencyName(code: string, language: Language): string {
  const names = new Intl.DisplayNames(LOCALE[language], { type: "currency" });
  return names.of(code) ?? code;
}

// A quantity or another plain number, with the 15 significant digits a sheet
// holds on to.
export function formatNumber(value: number, language: Language): string {
  return new Intl.NumberFormat(LOCALE[language], {
    maximumSignificantDigits: 15,
    signDisplay: "negative",
  }).format(value);
}

// A fraction as a percentage with one decimal: 0.125 is 12.5%. `plus` gives a
// rise its plus sign, as a gain or a day's move is written. The holdings
// table's day's move has two, as its drawing does (#505).
export function formatPercent(
  fraction: number,
  language: Language,
  plus = false,
  digits = 1,
): string {
  return new Intl.NumberFormat(LOCALE[language], {
    style: "percent",
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
    signDisplay: plus ? "exceptZero" : "negative",
  }).format(fraction);
}

export type CalendarDate = { year: number; month: number; day: number };

// A date in a cell is a count of days from 1899-12-30, with no time zone (#3).
// The sums are done in UTC, so the device's zone cannot move a date.
const DAY_ZERO = Date.UTC(1899, 11, 30);
const ONE_DAY = 86_400_000;

export function dateFromDay(dayNumber: number): CalendarDate {
  const date = new Date(DAY_ZERO + Math.floor(dayNumber) * ONE_DAY);
  return {
    year: date.getUTCFullYear(),
    month: date.getUTCMonth() + 1,
    day: date.getUTCDate(),
  };
}

export function dayFromDate({ year, month, day }: CalendarDate): number {
  return (Date.UTC(year, month - 1, day) - DAY_ZERO) / ONE_DAY;
}

// The hour and minute on the phone's clock, 24-hour, in both languages: 14:05;
// from another day, with its date, so an old read does not look like today's.
export function formatTime(ms: number, now = Date.now()): string {
  const time = new Date(ms);
  const two = (part: number) => String(part).padStart(2, "0");
  const clock = `${two(time.getHours())}:${two(time.getMinutes())}`;
  if (time.toDateString() === new Date(now).toDateString()) return clock;
  return `${time.getFullYear()}-${two(time.getMonth() + 1)}-${two(time.getDate())} ${clock}`;
}

// 2026-01-15 in both languages, as the sheet writes it.
export function formatDate(dayNumber: number): string {
  const { year, month, day } = dateFromDay(dayNumber);
  const two = (part: number) => String(part).padStart(2, "0");
  return `${year}-${two(month)}-${two(day)}`;
}
