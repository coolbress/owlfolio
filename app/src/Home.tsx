// Home (#172): the sheet's own figures, each read by name. Decided 2026-12-10:
// top to bottom, the warnings, total assets (largest), money in, gain with its
// four parts, then dividends, then the holdings now held (#173), then the foot.

import { formatTime } from "./format";
import { Holdings } from "./HoldingList";
import {
  type Amount,
  type Home as HomeFigures,
  money,
  signed,
} from "./homeFigures";
import type { SheetShown } from "./SheetLines";
import { type Language, words } from "./words";

// What is always under Home: when the sheet was last read, a button to read it
// again, the notice, and a link that opens the spreadsheet.
export function Foot({
  language,
  sheet: { readAt, pulling, just, retry, url },
}: {
  language: Language;
  sheet: SheetShown;
}) {
  const word = words[language];
  return (
    <footer>
      <p class="quiet">
        {readAt !== undefined && <>{word.homeReadAt(formatTime(readAt))} </>}
        <button
          type="button"
          class="button-secondary"
          disabled={pulling}
          aria-busy={pulling}
          onClick={retry}
        >
          {pulling ? word.homeReading : word.homeRefresh}
        </button>
        {/* Here, by the button, and not at the top where SheetLines is. */}
        {just && <span role="status"> {word.just}</span>}
      </p>
      <p class="quiet">{word.homeNotice}</p>
      {url && (
        <p>
          <a href={url} class="link" target="_blank" rel="noopener noreferrer">
            {word.homeOpenSheet}
          </a>
        </p>
      )}
    </footer>
  );
}

export function Home({
  language,
  figures,
  sheet,
  add,
}: {
  language: Language;
  figures: HomeFigures;
  // What the sheet's last read gave, for the foot.
  sheet: SheetShown;
  // Opens add-a-trade.
  add: () => void;
}) {
  const word = words[language];
  const { base } = figures;
  // A cell with no value is said so, never shown as 0.
  const plain = (n: Amount) =>
    n === null ? word.noValue : money(n, base, language);
  const withSign = (n: Amount) =>
    n === null ? word.noValue : signed(n, base, language);
  const tone = (n: Amount) =>
    n === null || n === 0 ? undefined : n > 0 ? "up" : "down";

  if (figures.empty) {
    return (
      <>
        <p class="total">{money(0, base, language)}</p>
        <p>{word.homeNone}</p>
        <button type="button" class="button-primary" onClick={add}>
          {word.homeFirst}
        </button>
        <Foot language={language} sheet={sheet} />
      </>
    );
  }
  const { total, netIn, gain, track, dividends } = figures;
  return (
    <>
      {figures.warnings.length > 0 && (
        <ul class="problem warnings">
          {figures.warnings.map((sentence) => (
            <li key={sentence}>{sentence}</li>
          ))}
        </ul>
      )}
      {total !== undefined && (
        <section class="card hero">
          <small class="quiet">{word.homeTotal}</small>
          <b class="total">{plain(total)}</b>
        </section>
      )}
      {(netIn !== undefined ||
        gain !== undefined ||
        figures.parts.length > 0) && (
        <section class="card">
          {netIn !== undefined && (
            <div class="figure">
              <small class="quiet">{word.homeNetIn}</small>
              <span>
                {plain(netIn)}
                {track && (
                  <small class="quiet">
                    {" "}
                    {track === "yes" ? word.homeNetInCash : word.homeNetInStock}
                  </small>
                )}
              </span>
            </div>
          )}
          {gain !== undefined && (
            <div class="figure">
              <small class="quiet">{word.homeGain}</small>
              <span class={tone(gain)}>{withSign(gain)}</span>
            </div>
          )}
          {figures.parts.length > 0 && (
            <ul class="parts">
              {figures.parts.map(({ label, amount }) => (
                <li key={label}>
                  {label} <span class={tone(amount)}>{withSign(amount)}</span>
                </li>
              ))}
            </ul>
          )}
        </section>
      )}
      {dividends && (
        <section class="card">
          <div class="figure">
            <small class="quiet">{word.homeDividends}</small>
            <span class="sentence">
              {word.homeDividendLine(
                plain(dividends.year),
                plain(dividends.twelve),
              )}
            </span>
          </div>
        </section>
      )}
      <Holdings
        language={language}
        base={base}
        holdings={figures.holdings}
        save={sheet.price}
        typed={sheet.typed}
        restored={sheet.restoredPrice}
      />
      <Foot language={language} sheet={sheet} />
    </>
  );
}
