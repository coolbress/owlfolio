// The Trades screen's words (#178). The empty list says what Home says with no
// trades (`homeNone`, `homeFirst`); a quantity is named by the form's word.
import type { Language } from "./words";

export const tradeListWords = {
  en: {
    newest: "Newest first",
    oldest: "Oldest first",
    missing: "This sheet has no trade list.",
  },
  ko: {
    newest: "최신순",
    oldest: "오래된순",
    missing: "시트에 거래 목록이 없습니다.",
  },
} satisfies Record<Language, unknown>;
