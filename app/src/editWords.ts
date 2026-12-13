// The words of editing a trade (#179), decided 2026-12-13: why a trade opens
// read-only, one sentence.
import type { Blocked, Unused } from "./editTrade";
import { tradeWords } from "./tradeWords";
import type { Language } from "./words";

type Why = Exclude<Blocked["why"], "unused">;

const editWords = {
  en: {
    // The sheet's To account column, which no form field shows.
    to: "To account",
    blocked: {
      kind: "The app doesn't know this type, so it can't be edited here.",
      noKind: "The type is empty, so it can't be edited here.",
      shared: "Another trade has the same ID, so it can't be edited here.",
      formula: "The ID cell holds a formula, so it can't be edited here.",
      noId: "This trade has no ID yet, so it can't be edited here.",
    },
    unused: (cells: string) =>
      `A cell this type doesn't use (${cells}) has a value, so it can't be edited here.`,
  },
  ko: {
    to: "받는 계좌",
    blocked: {
      kind: "앱이 모르는 구분이라 여기서 고칠 수 없습니다.",
      noKind: "구분이 비어 있어 여기서 고칠 수 없습니다.",
      shared: "다른 거래와 ID가 같아 여기서 고칠 수 없습니다.",
      formula: "ID 칸에 수식이 있어 여기서 고칠 수 없습니다.",
      noId: "아직 ID가 없어 여기서 고칠 수 없습니다.",
    },
    unused: (cells: string) =>
      `이 구분이 쓰지 않는 칸(${cells})에 값이 있어 여기서 고칠 수 없습니다.`,
  },
} satisfies Record<
  Language,
  {
    to: string;
    blocked: Record<Why, string>;
    unused: (cells: string) => string;
  }
>;

export function cannotEdit(blocked: Blocked, language: Language): string {
  const say = editWords[language];
  if (blocked.why !== "unused") return say.blocked[blocked.why];
  const name = (cell: Unused) =>
    cell === "to" ? say.to : tradeWords[language].label[cell];
  return say.unused(blocked.cells.map(name).join(", "));
}
