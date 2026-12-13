import { renderToString } from "preact-render-to-string";
import { expect, test } from "vitest";
import { App } from "./App";
import { type Editing, startEdit } from "./editForm";
import { openRow } from "./editTrade";
import { yourChanges } from "./editWords";
import type { SheetShown } from "./SheetLines";
import type { Value } from "./sheets";
import { edit } from "./tradeForm";
import type { Language } from "./words";

const ROW: Value[] = [
  ...[46037, 3, "ISA", "tA1", "매수", "005930"],
  ...["KRW", 2, 1000, 10, null, "memo"],
];
const opened = startEdit(openRow(ROW));
const changed = { ...opened, form: edit(opened.form, "amount", "3000") };

const draw = (
  start: Editing,
  more: Partial<NonNullable<SheetShown["edit"]>> = {},
  sheet: Partial<SheetShown> = {},
  language: Language = "ko",
) =>
  renderToString(
    <App
      language={language}
      screen="edit"
      go={() => {}}
      choose={() => {}}
      signOut={() => {}}
      sheet={{
        values: { owl_kinds: [["매수"], ["매도"]] },
        retry() {},
        url: "https://sheet",
        edit: { start, save: async () => ({ state: "gone" }), ...more },
        ...sheet,
      }}
    />,
  );
const SAVE = "disabled>저장</button>";

test("a trade opens filled, its type in the screen's language", () => {
  const html = draw(opened);
  expect(html).toContain("<h1>거래 고치기</h1>");
  for (const value of ["2026-01-15", "ISA", "005930", "KRW", "2", "1000"]) {
    expect(html).toContain(`value="${value}"`);
  }
  expect(draw(opened, {}, {}, "en")).toContain(
    '<option selected value="buy">Buy</option>',
  );
});

test("Save can be pressed only once something is changed", () => {
  expect(draw(opened)).toContain(SAVE);
  expect(draw(changed)).not.toContain(SAVE);
  expect(draw(changed)).toContain(">저장</button>");
});

test("after a sign-in, the line asks to press Save only when it can be pressed", () => {
  const restored = { restored: true } as const;
  const line = "Press Save to save it.";
  expect(draw(changed, restored, {}, "en")).toContain(line);
  // Before the sheet is read, its types are not known.
  const none: object = { values: undefined };
  const unread = draw(changed, restored, none, "en");
  const aside = draw({ ...opened, yours: { note: "" } }, restored, {}, "en");
  for (const html of [unread, aside]) {
    expect(html).not.toContain(line);
    expect(html).toContain("disabled>Save</button>");
  }
});

test("a failed read, or a type the sheet no longer lists, keeps the form as typed", () => {
  const sheet = {
    problem: "failed",
    values: { owl_kinds: [["매도"]] },
  } as const;
  for (const one of [sheet, { values: {} }]) {
    const html = draw(changed, {}, one as Partial<SheetShown>);
    expect(html).toContain('value="3000"');
    expect(html).toContain('<option selected value="buy">매수</option>');
  }
});

test("a row changed in the sheet says so, with the person's changes in one line", () => {
  const html = draw({
    ...opened,
    saving: { busy: false, done: { state: "changed", now: openRow(ROW) } },
    yours: { note: "", amount: "3000000" },
  });
  expect(html).toContain("시트에서 이 거래가 바뀌어 저장하지 않았습니다.");
  expect(html).toContain("고쳤던 값: 금액 3000000, 메모 (비움)</p>");
  expect(html).toContain(SAVE);
  expect(yourChanges({ date: 46037, kind: "sell", note: " " }, "en")).toBe(
    "Your changes: Date 2026-01-15, Type Sell, Note (empty)",
  );
});

test("trouble is said in the add form's words, and what the sheet said of a saved trade", () => {
  const after = (done: NonNullable<Editing["saving"]["done"]>) =>
    draw({ ...changed, saving: { busy: false, done } }, {}, { keep() {} });
  expect(after({ state: "again", why: "failed" })).toContain(
    "저장하지 못했습니다. 입력한 내용은 그대로 있습니다.",
  );
  const said = { text: "쪽지", level: "note" } as const;
  const html = after({ state: "saved", id: "tA1", cells: ROW, said });
  expect(html).toContain('<p role="status" class="quiet">쪽지</p>');
  expect(html).toContain(">그대로 두기</button>");
});

test("a trade the app cannot edit shows its values, why and the sheet's link, no form", () => {
  const transfer = ROW.with(4, "이체").with(10, "IRP");
  const html = draw(startEdit(openRow(transfer)));
  expect(html).toContain("<dt>구분</dt><dd>이체</dd>");
  expect(html).toContain("<dt>날짜</dt><dd>2026-01-15</dd>");
  expect(html).toContain("<dt>받는 계좌</dt><dd>IRP</dd>");
  expect(html).not.toContain("tA1");
  expect(html).not.toContain("<input");
  expect(html).not.toContain(">저장<");
  expect(html).toContain("앱이 모르는 구분이라 여기서 고칠 수 없습니다.");
  expect(html).toContain('href="https://sheet"');
  expect(html).toContain(">스프레드시트 열기</a>");
});

test("back with unsaved changes asks in the edit form's words", () => {
  const asking = { leave() {}, stay() {} };
  expect(draw(changed, {}, { asking })).toContain(
    "고친 내용이 저장되지 않았습니다. 버리고 나갈까요? <button",
  );
});
