// The holdings list's words (#173). Decided 2026-12-10: the sheet's own words,
// as on the rest of Home; a typed price is "Manual price" (the sheet's name for
// that cell), followed by its day where the sheet has one. A cell with no value
// is a dash, never 0.
import type { Language } from "./words";

export const holdingWords = {
  en: {
    title: "Holdings",
    // Decided 2026-12-10: column U is a share of all holdings' value, cash
    // left out, so the words say of what (#173).
    weight: (percent: string) => `${percent} of holdings`,
    quantity: "Quantity",
    average: "Average cost",
    price: "Price",
    today: "Today",
    realised: "Realized gain",
    income: "Dividends and interest",
    noQuote: "No quote",
    manual: (day: string | undefined) =>
      day === undefined ? "Manual price" : `Manual price ${day}`,
    none: "–",
  },
  ko: {
    title: "보유종목",
    weight: (percent: string) => `보유종목 중 ${percent}`,
    quantity: "수량",
    average: "평균단가",
    price: "현재가",
    today: "오늘 등락",
    realised: "실현손익",
    income: "배당·이자",
    noQuote: "시세 없음",
    manual: (day: string | undefined) =>
      day === undefined ? "수동 현재가" : `수동 현재가 ${day}`,
    none: "–",
  },
} satisfies Record<Language, unknown>;
