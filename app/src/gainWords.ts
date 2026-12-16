// The gains screen's words (#505). `sign` is the base currency's, named in the
// titles so that the amounts under them carry none.
import type { Language } from "./words";

export const gainWords = {
  en: {
    made: (sign: string) => `Gain (${sign})`,
    ofDeposits: (rate: string) => `${rate} on money put in`,
    xirr: "Annualized return",
    xirrNote: "Under a year, it is not annualized",
    parts: (sign: string) => `Where the gain came from (${sign})`,
    shareNote: "% is of the gain",
    total: "Total",
    months: (sign: string) => `Dividends and interest by month (${sign})`,
    twelve: (amount: string) => `12 months ${amount}`,
    now: "This month",
    past: "Earlier months",
    noMonths: "No dividends or interest in the last 12 months",
    none: "–",
  },
  ko: {
    made: (sign: string) => `번 돈 (${sign})`,
    ofDeposits: (rate: string) => `넣은 돈 대비 ${rate}`,
    xirr: "연환산 수익률",
    xirrNote: "1년 미만이면 연환산하지 않은 값",
    parts: (sign: string) => `번 돈의 구성 (${sign})`,
    shareNote: "%는 번 돈에서의 몫",
    total: "합계",
    months: (sign: string) => `달별 배당·이자 (${sign})`,
    twelve: (amount: string) => `12개월 ${amount}`,
    now: "이번 달",
    past: "지난 달들",
    noMonths: "최근 12개월 배당·이자 없음",
    none: "–",
  },
} satisfies Record<Language, unknown>;
