// The words of editing a trade (#179), decided 2026-12-13: why a trade opens
// read-only, and why a save wrote nothing, one sentence each.
import {
  asText,
  type Blocked,
  COL,
  FIELD_COL,
  isBlank,
  type Unused,
} from "./editTrade";
import { formatDate } from "./format";
import type { EditDone } from "./saveEdit";
import type { Value } from "./sheets";
import { type Draft, kindOf, kindWord } from "./trade";
import { tradeWords } from "./tradeWords";
import type { Language } from "./words";
import { ID_COLUMN, ORDER_COLUMN } from "./write";

type Why = Exclude<Blocked["why"], "unused">;

const editWords = {
  en: {
    // The sheet's To account column, which no form field shows.
    to: "To account",
    order: "Order",
    blocked: {
      kind: "The app doesn't know this type, so it can't be edited here.",
      noKind: "The type is empty, so it can't be edited here.",
      shared: "Another trade has the same ID, so it can't be edited here.",
      formula: "The ID cell holds a formula, so it can't be edited here.",
      noId: "This trade has no ID yet, so it can't be edited here.",
    },
    unused: (cells: string) =>
      `A cell this type doesn't use (${cells}) has a value, so it can't be edited here.`,
    outside: "This row is below the trades block, so it can't be edited here.",
    changed:
      "This trade changed in the sheet, so nothing was saved. These are its values now.",
    gone: "This trade is no longer in the sheet, so nothing was saved.",
    formula: (cells: string) =>
      `The sheet has a formula in ${cells}, so nothing was saved. Change it in the sheet.`,
    moved: (row: number) =>
      `The sheet changed during the save. Check input sheet row ${row}.`,
    yours: (values: string) => `Your changes: ${values}`,
    empty: "(empty)",
    leave: "Your changes aren't saved. Leave and discard them?",
  },
  ko: {
    to: "받는 계좌",
    order: "순서",
    blocked: {
      kind: "앱이 모르는 구분이라 여기서 고칠 수 없습니다.",
      noKind: "구분이 비어 있어 여기서 고칠 수 없습니다.",
      shared: "다른 거래와 ID가 같아 여기서 고칠 수 없습니다.",
      formula: "ID 칸에 수식이 있어 여기서 고칠 수 없습니다.",
      noId: "아직 ID가 없어 여기서 고칠 수 없습니다.",
    },
    unused: (cells: string) =>
      `이 구분이 쓰지 않는 칸(${cells})에 값이 있어 여기서 고칠 수 없습니다.`,
    outside: "거래 구역 아래에 있는 줄이라 여기서 고칠 수 없습니다.",
    changed:
      "시트에서 이 거래가 바뀌어 저장하지 않았습니다. 지금 시트의 값을 보여 드립니다.",
    gone: "이 거래가 시트에 없어 저장하지 않았습니다.",
    formula: (cells: string) =>
      `시트의 ${cells} 칸에 수식이 있어 저장하지 않았습니다. 시트에서 고쳐 주세요.`,
    moved: (row: number) =>
      `저장하는 사이 시트가 바뀌었습니다. 입력 시트 ${row}행을 확인해 주세요.`,
    yours: (values: string) => `고쳤던 값: ${values}`,
    empty: "(비움)",
    leave: "고친 내용이 저장되지 않았습니다. 버리고 나갈까요?",
  },
} satisfies Record<
  Language,
  {
    to: string;
    order: string;
    blocked: Record<Why, string>;
    unused: (cells: string) => string;
    outside: string;
    changed: string;
    gone: string;
    formula: (cells: string) => string;
    moved: (row: number) => string;
    yours: (values: string) => string;
    empty: string;
    leave: string;
  }
>;

export const leaveWords = (language: Language) => editWords[language].leave;

type Name = keyof typeof tradeWords.en.label;
// A trade's parts in the sheet's column order.
const NAMES = (
  Object.entries({ ...COL, ...FIELD_COL }) as [Name | "to", number][]
).sort(([, a], [, b]) => a - b);

// The person's changes a row changed in the sheet took out of the form, one
// line; a cell they emptied is said so.
export function yourChanges(yours: Partial<Draft>, language: Language): string {
  const say = editWords[language];
  const values = NAMES.flatMap(([name]) => {
    if (name === "to" || !(name in yours)) return [];
    const value = yours[name];
    const text =
      typeof value === "number"
        ? formatDate(value)
        : name === "kind" && yours.kind
          ? kindWord(yours.kind, language)
          : value?.trim();
    return [`${tradeWords[language].label[name]} ${text || say.empty}`];
  });
  return say.yours(values.join(", "));
}

// What a read-only trade's cells hold, each with its column's name; an empty
// one is left out, and so are the hidden Order and the ID.
export function heldCells(
  cells: readonly Value[],
  language: Language,
): [string, string][] {
  return NAMES.flatMap(([name, column]) => {
    const cell = cells[column];
    if (isBlank(cell)) return [];
    const kind = name === "kind" && kindOf(String(cell));
    const text =
      name === "date" && typeof cell === "number"
        ? formatDate(cell)
        : kind
          ? kindWord(kind, language)
          : asText(cell);
    const label =
      name === "to" ? editWords[language].to : tradeWords[language].label[name];
    return [[label, text]];
  });
}

export function cannotEdit(blocked: Blocked, language: Language): string {
  const say = editWords[language];
  if (blocked.why !== "unused") return say.blocked[blocked.why];
  const name = (cell: Unused) =>
    cell === "to" ? say.to : tradeWords[language].label[cell];
  return say.unused(blocked.cells.map(name).join(", "));
}

// Columns by the names the form gives them, the two hidden ones by the sheet's
// own headings (#180).
export function columnNames(
  columns: readonly number[],
  language: Language,
): string {
  const say = editWords[language];
  const name = (column: number) => {
    if (column === ID_COLUMN) return "ID";
    if (column === ORDER_COLUMN) return say.order;
    const [found] = NAMES.find(([, c]) => c === column) ?? ["to"];
    return found === "to" ? say.to : tradeWords[language].label[found];
  };
  return columns.map(name).join(", ");
}

// Why a save wrote nothing, or where to look; none for a saved trade, and none
// for trouble, which the add form's words say (`SaveLine`).
export function notSaved(
  done: EditDone,
  language: Language,
): string | undefined {
  const say = editWords[language];
  // The add form's sentence for the same case (#177).
  if ("first" in done) return tradeWords[language].save.kept;
  switch (done.state) {
    case "changed":
      return say.changed;
    case "gone":
      return say.gone;
    case "outside":
      return say.outside;
    case "shared":
      return say.blocked.shared;
    case "moved":
      return say.moved(done.row);
    case "formula": {
      if (done.columns.includes(ID_COLUMN)) return say.blocked.formula;
      return say.formula(columnNames(done.columns, language));
    }
    default:
      return undefined;
  }
}
