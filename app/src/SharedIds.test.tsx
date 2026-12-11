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

test("three trades sharing IDs are counted; with one row per ID nothing shows", () => {
  const rows = [row("tA", "A"), row("ta", "B"), row("tA", "C")];
  expect(
    renderToString(<SharedIds language="en" values={sheet(rows)} />),
  ).toContain("3 trades share IDs, so each copied row gets a new one: ");
  const apart = [row("tA", "A"), row("tB", "B")];
  expect(
    renderToString(<SharedIds language="en" values={sheet(apart)} />),
  ).toBe("");
});
