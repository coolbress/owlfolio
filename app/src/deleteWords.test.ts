import { expect, test } from "vitest";
import type { DeleteDone } from "./deleteTrade";
import { askWords, notDeleted } from "./deleteWords";
import type { Value } from "./sheets";
import { listedTrade } from "./trades";

const ROW: Value[] = [
  ...[46037, 3, "ISA", "tA1", "매수", "005930"],
  ...["KRW", 2, 1000000, 10, null, "memo"],
];
const VALUES = { owl_base_currency: [["KRW"]] };
const ask = (row: Value[], language: "ko" | "en") =>
  askWords(listedTrade(VALUES, row, language), language);

test("the question names the trade by date, type, code and amount, and says how it comes back", () => {
  expect(ask(ROW, "ko")).toBe(
    "2026-01-15 매수 005930 ₩1,000,000 거래를 삭제할까요? 시트에서 지워지며, Google Sheets의 버전 기록에서 되돌릴 수 있습니다.",
  );
  expect(ask(ROW, "en")).toBe(
    "Delete this trade: 2026-01-15 Buy 005930 ₩1,000,000? It leaves the sheet; Google Sheets' version history can bring it back.",
  );
});

test("a part the trade lacks is left out, and an amount is in its own currency", () => {
  // A blank currency is the sheet's base.
  const deposit = ROW.with(4, "입금").with(5, null).with(6, null);
  expect(ask(deposit, "ko")).toContain("2026-01-15 입금 ₩1,000,000 거래를");
  const split = ROW.with(4, "분할").with(6, null).with(8, null);
  expect(ask(split, "ko")).toContain("2026-01-15 분할 005930 거래를");
  const dollars = ROW.with(5, "AAPL").with(6, "USD").with(8, 1234.5);
  expect(ask(dollars, "en")).toContain("Buy AAPL $1,234.50?");
});

const blocked = { cells: [], blocked: { why: "kind" } } as const;
const changed = { ...blocked, cells: [] };

test.each<[DeleteDone, string, string]>([
  [
    { state: "changed", now: changed },
    "시트에서 이 거래가 바뀌어 삭제하지 않았습니다. 지금 시트의 값을 보여 드립니다.",
    "This trade changed in the sheet, so it was not deleted. These are its values now.",
  ],
  [
    { state: "gone" },
    "이 거래는 이미 시트에 없습니다.",
    "This trade is already gone from the sheet.",
  ],
  [
    { state: "formula", columns: [8] },
    "시트의 금액 칸에 수식이 있어 삭제하지 않았습니다. 시트에서 지워 주세요.",
    "The sheet has a formula in Amount, so the trade was not deleted. Delete it in the sheet.",
  ],
  [
    // The hidden columns and To account are named too.
    { state: "formula", columns: [1, 3, 10, 11] },
    "시트의 순서, ID, 받는 계좌, 메모 칸에 수식이 있어 삭제하지 않았습니다. 시트에서 지워 주세요.",
    "The sheet has a formula in Order, ID, To account, Note, so the trade was not deleted. Delete it in the sheet.",
  ],
  [
    { state: "shared", indexes: [0, 1] },
    "다른 거래와 ID가 같아 삭제하지 않았습니다. 시트에서 지워 주세요.",
    "Another trade has the same ID, so the trade was not deleted. Delete it in the sheet.",
  ],
  [
    { state: "outside", indexes: [900] },
    "거래 구역 아래에 있는 줄이라 삭제하지 않았습니다. 시트에서 지워 주세요.",
    "This row is below the trades block, so the trade was not deleted. Delete it in the sheet.",
  ],
  [
    { state: "moved", row: 12, written: true },
    "삭제하는 사이 시트가 바뀌어 다른 거래가 지워졌을 수 있습니다. 버전 기록에서 입력 시트 12행을 확인해 주세요.",
    "The sheet changed during the delete, so another trade may have been erased. Check input sheet row 12 in the version history.",
  ],
  [
    { state: "again", why: "failed", sent: true },
    "삭제했는지 확인하지 못했습니다. 다시 시도해 주세요.",
    "Couldn't confirm the delete. Try again.",
  ],
  [
    { state: "again", why: "signedOut" },
    "삭제하려면 다시 로그인해 주세요.",
    "Sign in again to delete.",
  ],
  [
    { state: "again", why: "busy" },
    "지금 Google 시트가 바쁩니다. 잠시 뒤 다시 시도해 주세요.",
    "Google Sheets is busy. Please try again in a moment.",
  ],
])("a delete answered %o says why, in the decided words", (done, ko, en) => {
  expect(notDeleted(done, "ko")).toBe(ko);
  expect(notDeleted(done, "en")).toBe(en);
});

test("a deleted trade has no reason to give", () => {
  expect(notDeleted({ state: "deleted" }, "ko")).toBeUndefined();
});
