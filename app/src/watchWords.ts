// The watch screen's words (#505). The three tags are the sheet's own words for
// its codes, in each language; `sign` is the base currency's.
import type { Language } from "./words";

export const watchWords = {
  en: {
    warn: "Caution",
    note: "Note",
    good: "Good",
    map: (sign: string) => `Today's map (${sign})`,
    today: (amount: string) => `Today ${amount}`,
  },
  ko: {
    warn: "주의",
    note: "참고",
    good: "양호",
    map: (sign: string) => `오늘의 지도 (${sign})`,
    today: (amount: string) => `오늘 ${amount}`,
  },
} satisfies Record<Language, unknown>;
