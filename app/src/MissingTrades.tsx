// Saved trades the sheet no longer holds (#177). Decided 2026-12-10: under the
// heading of every screen of the sheet, each as the trade list draws it, with
// "add it again?" and its two buttons; "add again" saves it there and then.
import type { SheetShown } from "./SheetLines";
import { Row } from "./TradeList";
import { readTrades } from "./trades";
import { type Language, words } from "./words";

const STYLE = { problem: "problem", note: "quiet", plain: undefined } as const;

export function MissingTrades({
  language,
  sheet,
}: {
  language: Language;
  sheet: SheetShown;
}) {
  const { missing } = sheet;
  if (!missing) return null;
  const say = words[language].trade.save;
  const gate = sheet.values?.owl_base_currency;
  return (
    <>
      {missing.list().map(({ key, cells, adding, done }) => {
        // The cells as the trade list reads a row, the sheet's base with them.
        const listed = readTrades(
          { owl_trades: [cells], ...(gate && { owl_base_currency: gate }) },
          "newest",
          language,
        );
        const trade = Array.isArray(listed) ? listed[0] : undefined;
        const added = done?.state === "saved" ? done : undefined;
        const said = added?.said;
        return (
          <section key={key}>
            {trade && (
              <ul class="trades">
                <Row trade={trade} language={language} />
              </ul>
            )}
            {added ? (
              <>
                <p role="status">{say.addedAgain}</p>
                {/* The sheet's sentence, styled as the form's save line does. */}
                {said && (
                  <p
                    role={said.level === "problem" ? "alert" : "status"}
                    class={STYLE[said.level]}
                  >
                    {said.text}
                  </p>
                )}
              </>
            ) : (
              <>
                {done && (
                  <p role="alert" class="problem">
                    {say.notAdded}
                  </p>
                )}
                <p role="alert">
                  {say.missing}{" "}
                  <button
                    type="button"
                    disabled={adding}
                    aria-busy={adding}
                    onClick={() => missing.add(key)}
                  >
                    {say.addAgain}
                  </button>{" "}
                  <button
                    type="button"
                    disabled={adding}
                    onClick={() => missing.drop(key)}
                  >
                    {say.dontAdd}
                  </button>
                </p>
              </>
            )}
          </section>
        );
      })}
    </>
  );
}
