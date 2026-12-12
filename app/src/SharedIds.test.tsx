import { renderToString } from "preact-render-to-string";
import { expect, test } from "vitest";
import type { Values } from "./homeFigures";
import { SharedIds } from "./SharedIds";
import type { Value } from "./sheets";

// A row of `owl_trades` holding an ID: date, order, account, ID, type, code.
const row = (id: string, code: string, kind = "매수"): Value[] => [
  46000,
  null,
  "ISA",
  id,
  kind,
  code,
];
const sheet = (rows: Value[][]): Values => ({ owl_trades: rows });

test("trades sharing an ID are named in one quiet sentence, in the screen's language", () => {
  const rows = [row("tAAAAAAA1", "005930"), row("tAAAAAAA1", "005930")];
  expect(renderToString(<SharedIds language="ko" values={sheet(rows)} />)).toBe(
    '<p role="status" class="quiet">거래 2건이 같은 ID를 함께 쓰고 있어 ' +
      "복사된 줄에 새 ID를 붙입니다: 2025-12-09 매수 005930, " +
      "2025-12-09 매수 005930.</p>",
  );
  expect(renderToString(<SharedIds language="en" values={sheet(rows)} />)).toBe(
    '<p role="status" class="quiet">2 trades share one ID, so the copied ' +
      "row gets a new one: 2025-12-09 Buy 005930, 2025-12-09 Buy 005930.</p>",
  );
});

test("a copy the app cannot give a new ID gets its own sentence, naming its sheet row", () => {
  const rows = [row("tA", "", "입금"), row("tA", "", "입금")];
  const unsplit = [{ index: 1, id: "TA", row: 212 }];
  const said = (language: "ko" | "en") =>
    renderToString(
      <SharedIds language={language} values={sheet(rows)} unsplit={unsplit} />,
    );
  expect(said("ko")).toBe(
    '<p role="status" class="quiet">앱이 새 ID를 붙일 수 없는 줄이 있습니다: ' +
      "입력 시트 212행 (2025-12-09 입금). 시트에서 그 줄을 거래 구역의 빈 줄로 " +
      "옮겨 주세요.</p>",
  );
  expect(said("en")).toBe(
    '<p role="status" class="quiet">The app cannot give this row a new ID: ' +
      "input sheet row 212 (2025-12-09 Deposit). Move the row into an empty " +
      "row of the trades block in the sheet.</p>",
  );
});

test("a copy the app can fix keeps today's sentence beside one it cannot", () => {
  const rows = [row("tA", "A"), row("tB", "B"), row("tA", "A"), row("tB", "B")];
  const html = renderToString(
    <SharedIds
      language="en"
      values={sheet(rows)}
      unsplit={[{ index: 2, id: "TA", row: 7 }]}
    />,
  );
  expect(html).toBe(
    '<p role="status" class="quiet">2 trades share one ID, so the copied ' +
      "row gets a new one: 2025-12-09 Buy B, 2025-12-09 Buy B.</p>" +
      '<p role="status" class="quiet">The app cannot give this row a new ID: ' +
      "input sheet row 7 (2025-12-09 Buy A). Move the row into an empty " +
      "row of the trades block in the sheet.</p>",
  );
});

test("once the copy's ID cell is cleared, neither sentence shows", () => {
  const rows = [row("tA", "A"), row("", "A")];
  const html = renderToString(
    <SharedIds
      language="en"
      values={sheet(rows)}
      unsplit={[{ index: 1, id: "TA", row: 6 }]}
    />,
  );
  expect(html).toBe("");
});

test("trades are counted with the IDs they share; with one row per ID nothing shows", () => {
  const said = (rows: Value[][]) =>
    renderToString(<SharedIds language="en" values={sheet(rows)} />);
  const one = [row("tA", "A"), row("ta", "B"), row("tA", "C")];
  expect(said(one)).toContain(
    "3 trades share one ID, so each copied row gets a new one: ",
  );
  const two = [row("tA", "A"), row("tB", "B"), row("tA", "C"), row("tB", "D")];
  expect(said(two)).toContain(
    "4 trades share 2 IDs, so each copied row gets a new one: ",
  );
  const apart = [row("tA", "A"), row("tB", "B")];
  expect(
    renderToString(<SharedIds language="en" values={sheet(apart)} />),
  ).toBe("");
});
