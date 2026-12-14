// The words of deleting a trade (#180), decided 2026-12-13: the question, its
// buttons, and why a delete removed nothing, one sentence each.
import type { DeleteDone } from "./deleteTrade";
import { columnNames } from "./editWords";
import { formatNumber } from "./format";
import { money } from "./homeFigures";
import { type Listed, nameOf } from "./trades";
import { type Language, words } from "./words";

const en = {
  // Opens the question; "Delete" and "Cancel" answer it.
  button: "Delete trade",
  yes: "Delete",
  cancel: "Cancel",
  // Said on the screen returned to.
  deleted: "Deleted.",
  ask: (trade: string) =>
    `Delete this trade: ${trade}? It leaves the sheet; Google Sheets' version history can bring it back.`,
  changed:
    "This trade changed in the sheet, so it was not deleted. These are its values now.",
  gone: "This trade is already gone from the sheet.",
  formula: (cells: string) =>
    `The sheet has a formula in ${cells}, so the trade was not deleted. Delete it in the sheet.`,
  shared:
    "Another trade has the same ID, so the trade was not deleted. Delete it in the sheet.",
  outside:
    "This row is below the trades block, so the trade was not deleted. Delete it in the sheet.",
  moved: (row: number) =>
    `The sheet changed during the delete, so another trade may have been erased. Check input sheet row ${row} in the version history.`,
  trouble: "Couldn't confirm the delete. Try again.",
  signedOut: "Sign in again to delete.",
};

export const deleteWords: Record<Language, typeof en> = {
  en,
  ko: {
    button: "거래 삭제",
    yes: "삭제",
    cancel: "취소",
    deleted: "삭제했습니다.",
    ask: (trade) =>
      `${trade} 거래를 삭제할까요? 시트에서 지워지며, Google Sheets의 버전 기록에서 되돌릴 수 있습니다.`,
    changed:
      "시트에서 이 거래가 바뀌어 삭제하지 않았습니다. 지금 시트의 값을 보여 드립니다.",
    gone: "이 거래는 이미 시트에 없습니다.",
    formula: (cells) =>
      `시트의 ${cells} 칸에 수식이 있어 삭제하지 않았습니다. 시트에서 지워 주세요.`,
    shared: "다른 거래와 ID가 같아 삭제하지 않았습니다. 시트에서 지워 주세요.",
    outside:
      "거래 구역 아래에 있는 줄이라 삭제하지 않았습니다. 시트에서 지워 주세요.",
    moved: (row) =>
      `삭제하는 사이 시트가 바뀌어 다른 거래가 지워졌을 수 있습니다. 버전 기록에서 입력 시트 ${row}행을 확인해 주세요.`,
    trouble: "삭제했는지 확인하지 못했습니다. 다시 시도해 주세요.",
    signedOut: "삭제하려면 다시 로그인해 주세요.",
  },
};

// The question, naming the trade as the list does: date, type, code, amount.
export function askWords(trade: Listed, language: Language): string {
  const { amount, currency } = trade;
  const figure =
    typeof amount !== "number"
      ? amount
      : currency
        ? money(amount, currency, language)
        : formatNumber(amount, language);
  const name = nameOf(trade);
  return deleteWords[language].ask(figure ? `${name} ${figure}` : name);
}

// Why a delete removed nothing, or where to look; none for a deleted trade.
export function notDeleted(
  done: DeleteDone,
  language: Language,
): string | undefined {
  const say = deleteWords[language];
  switch (done.state) {
    case "deleted":
      return undefined;
    case "changed":
    case "gone":
    case "shared":
    case "outside":
      return say[done.state];
    case "formula":
      return say.formula(columnNames(done.columns, language));
    case "moved":
      return say.moved(done.row);
    case "other":
      return say.trouble;
    case "again":
      if (done.why === "busy") return words[language].busy;
      return done.why === "signedOut" ? say.signedOut : say.trouble;
  }
}
