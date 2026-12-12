// The Trades screen's words (#178). The empty list says what Home says with no
// trades (`homeNone`, `homeFirst`); a quantity is named by the form's word.
import type { Language } from "./words";

export const tradeListWords = {
  en: {
    newest: "Newest first",
    oldest: "Oldest first",
    missing: "This sheet has no trade list.",
    // Trades sharing `ids` IDs (#171), named by date, type and code.
    shared: (count: number, ids: number, names: string) =>
      count === 2
        ? `2 trades share one ID, so the copied row gets a new one: ${names}.`
        : `${count} trades share ${ids === 1 ? "one ID" : `${ids} IDs`}, so each copied row gets a new one: ${names}.`,
    // A copy the app cannot give a new ID (#373): its sheet row and trade.
    unsplit: (row: number, name: string) =>
      `The app cannot give this row a new ID: input sheet row ${row} (${name}). Move the row into an empty row of the trades block in the sheet.`,
  },
  ko: {
    newest: "최신순",
    oldest: "오래된순",
    missing: "시트에 거래 목록이 없습니다.",
    shared: (count: number, _ids: number, names: string) =>
      `거래 ${count}건이 같은 ID를 함께 쓰고 있어 복사된 줄에 새 ID를 붙입니다: ${names}.`,
    unsplit: (row: number, name: string) =>
      `앱이 새 ID를 붙일 수 없는 줄이 있습니다: 입력 시트 ${row}행 (${name}). 시트에서 그 줄을 거래 구역의 빈 줄로 옮겨 주세요.`,
  },
} satisfies Record<Language, unknown>;
