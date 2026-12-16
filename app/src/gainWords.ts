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
    twelve: (sign: string) => `Dividends and interest, 12 months (${sign})`,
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
    twelve: (sign: string) => `배당·이자 12개월 (${sign})`,
    none: "–",
  },
} satisfies Record<Language, unknown>;
