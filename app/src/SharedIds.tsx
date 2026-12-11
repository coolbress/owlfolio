// Trades whose ID another row holds, as a copied row leaves (#171). Decided
// 2026-12-11: one sentence under the heading of every screen of the sheet, a
// quiet note, saying the copy gets a new ID; it goes once a read finds one
// row per ID. A copy the app cannot give one, below the block or with a
// formula ID, gets its own sentence in its place, naming its sheet row (#373).

import { formatDate } from "./format";
import type { Values } from "./homeFigures";
import { tradeListWords } from "./tradeListWords";
import { type Listed, sharedTrades, type Unsplit } from "./trades";
import type { Language } from "./words";

// A trade by its date, type and code.
const nameOf = ({ date, kind, code }: Listed) =>
  [typeof date === "number" ? formatDate(date) : date, kind, code]
    .filter((part) => part !== undefined && part !== "")
    .join(" ");

export function SharedIds({
  language,
  values,
  unsplit = [],
}: {
  language: Language;
  values: Values;
  unsplit?: readonly Unsplit[];
}) {
  const shared = sharedTrades(values, language, unsplit);
  const words = tradeListWords[language];
  if (shared.trades.length === 0 && shared.unsplit.length === 0) return null;
  return (
    <>
      {shared.trades.length > 0 && (
        <p role="status" class="quiet">
          {words.shared(
            shared.trades.length,
            shared.ids,
            shared.trades.map(nameOf).join(", "),
          )}
        </p>
      )}
      {shared.unsplit.map((trade) => (
        <p key={trade.row} role="status" class="quiet">
          {words.unsplit(trade.row, nameOf(trade))}
        </p>
      ))}
    </>
  );
}
