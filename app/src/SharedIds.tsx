// Trades whose ID another row holds, as a copied row leaves (#171). Decided
// 2026-12-11: one sentence under the heading of every screen of the sheet, a
// quiet note, saying the copy gets a new ID; it goes once a read finds one
// row per ID.

import { formatDate } from "./format";
import type { Values } from "./homeFigures";
import { tradeListWords } from "./tradeListWords";
import { sharedTrades } from "./trades";
import type { Language } from "./words";

export function SharedIds({
  language,
  values,
}: {
  language: Language;
  values: Values;
}) {
  const { trades, ids } = sharedTrades(values, language);
  if (trades.length === 0) return null;
  const names = trades.map(({ date, kind, code }) =>
    [typeof date === "number" ? formatDate(date) : date, kind, code]
      .filter((part) => part !== undefined && part !== "")
      .join(" "),
  );
  return (
    <p role="status" class="quiet">
      {tradeListWords[language].shared(trades.length, ids, names.join(", "))}
    </p>
  );
}
