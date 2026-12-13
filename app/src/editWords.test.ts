import { expect, test } from "vitest";
import { notSaved } from "./editWords";

test("what was not saved says why, in the decided words", () => {
  const now = { cells: [], blocked: { why: "kind" } } as const;
  expect(notSaved({ state: "changed", now: { ...now, cells: [] } }, "ko")).toBe(
    "시트에서 이 거래가 바뀌어 저장하지 않았습니다. 지금 시트의 값을 보여 드립니다.",
  );
  expect(notSaved({ state: "gone" }, "en")).toBe(
    "This trade is no longer in the sheet, so nothing was saved.",
  );
  expect(notSaved({ state: "formula", columns: [8] }, "ko")).toBe(
    "시트의 금액 칸에 수식이 있어 저장하지 않았습니다. 시트에서 고쳐 주세요.",
  );
  expect(notSaved({ state: "formula", columns: [0, 4, 11] }, "en")).toBe(
    "The sheet has a formula in Date, Type, Note, so nothing was saved. Change it in the sheet.",
  );
  // The ID's own formula: the read-only view's sentence.
  expect(notSaved({ state: "formula", columns: [3] }, "ko")).toBe(
    "ID 칸에 수식이 있어 여기서 고칠 수 없습니다.",
  );
  expect(notSaved({ state: "shared", indexes: [0, 1] }, "en")).toBe(
    "Another trade has the same ID, so it can't be edited here.",
  );
  expect(notSaved({ state: "outside", indexes: [900] }, "ko")).toBe(
    "거래 구역 아래에 있는 줄이라 여기서 고칠 수 없습니다.",
  );
  expect(
    notSaved({ state: "moved", row: 12, written: true, sent: [] }, "ko"),
  ).toBe("저장하는 사이 시트가 바뀌었습니다. 입력 시트 12행을 확인해 주세요.");
  // An earlier save landed unseen: "nothing was saved" would be untrue.
  expect(notSaved({ state: "formula", columns: [8], first: true }, "ko")).toBe(
    "처음 값이 저장돼 있고, 고친 내용은 적히지 않았습니다.",
  );
  // Trouble is said in the add form's words, and a saved trade has no reason.
  expect(notSaved({ state: "again", why: "failed" }, "ko")).toBeUndefined();
});
