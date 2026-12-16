// Home (#172): the sheet's own figures, each read by name. Top to bottom
// (#502, #505): the sheet's data warning, total assets (largest), the gain and
// today's change, the pictures' place, the section rows and the foot. The rest
// is on the screens the rows open.

import { ChartPlace } from "./ChartPlace";
import { formatTime } from "./format";
import type { Screen } from "./frame";
import { HomeRows } from "./HomeRows";
import {
  type Amount,
  type Home as HomeFigures,
  money,
  ratio,
  signed,
} from "./homeFigures";
import type { SheetShown } from "./SheetLines";
import { type Language, words } from "./words";

// One of the two figures under the total (#502): its label, the sheet's rate
// when there is one (it folds away where the cell is narrow, as on large text)
// and the amount under it.
function Cell({
  label,
  amount,
  amountTone,
  rate,
}: {
  label: string;
  amount: string;
  amountTone: string | undefined;
  rate: { text: string; tone: string | undefined } | undefined;
}) {
  return (
    <div class="cell" style={`--len:${amount.length}`}>
      <small class="quiet">{label}</small>
      {rate && <b class={`rate ${rate.tone ?? ""}`.trim()}>{rate.text}</b>}
      <span class={amountTone}>{amount}</span>
    </div>
  );
}

// In the top row on Home (#502): when the sheet was last read, a button to read
// it again, and "just refreshed" by the button, not where SheetLines is.
export function ReadAgain({
  language,
  sheet: { readAt, pulling, just, retry },
}: {
  language: Language;
  sheet: SheetShown;
}) {
  const word = words[language];
  return (
    <>
      {readAt !== undefined && (
        // The row shows the time alone; a screen reader hears the words too.
        <time class="quiet">
          <span aria-hidden="true">{formatTime(readAt)}</span>
          <span class="sr">{word.homeReadAt(formatTime(readAt))}</span>
        </time>
      )}
      <button
        type="button"
        class="gear"
        aria-label={pulling ? word.homeReading : word.homeRefresh}
        disabled={pulling}
        aria-busy={pulling}
        onClick={retry}
      >
        <svg viewBox="0 0 24 24" aria-hidden="true">
          <path d="M20 12a8 8 0 1 1-2.3-5.6M20 4v5h-5" />
        </svg>
      </button>
      {just && (
        <span role="status" class="just">
          {word.just}
        </span>
      )}
    </>
  );
}

// A figure as Home writes it.
function said(base: string, language: Language) {
  const word = words[language];
  return {
    // A cell with no value is said so, never shown as 0.
    plain: (n: Amount) =>
      n === null ? word.noValue : money(n, base, language),
    withSign: (n: Amount) =>
      n === null ? word.noValue : signed(n, base, language),
    // A figure that is zero, or rounds to zero as written, takes no colour (#468).
    tone: (n: Amount) =>
      n === null || money(n, base, language) === money(0, base, language)
        ? undefined
        : n > 0
          ? "up"
          : "down",
  };
}

// The sheet's warning about its data, over the figures it is about.
export function Warnings({ sentence }: { sentence: string | undefined }) {
  if (!sentence) return null;
  return (
    <ul class="problem warnings">
      <li>{sentence}</li>
    </ul>
  );
}

// What is always under Home: the notice, and a link that opens the spreadsheet.
export function Foot({
  language,
  sheet: { url },
}: {
  language: Language;
  sheet: SheetShown;
}) {
  const word = words[language];
  return (
    <footer>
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
  go,
}: {
  language: Language;
  figures: HomeFigures;
  // What the sheet's last read gave, for the foot.
  sheet: SheetShown;
  // Opens add-a-trade, or the screen of a section row.
  go: (to: Screen) => void;
}) {
  const word = words[language];
  const { base } = figures;
  const { plain, withSign, tone } = said(base, language);

  if (figures.empty) {
    return (
      <>
        <p class="total">{money(0, base, language)}</p>
        <p>{word.homeNone}</p>
        <button type="button" class="button-primary" onClick={() => go("add")}>
          {word.homeFirst}
        </button>
        <Foot language={language} sheet={sheet} />
      </>
    );
  }
  const { total, gain } = figures;
  const { returnRate, todayChange, todayRate } = figures;
  return (
    <>
      <Warnings sentence={figures.dataWarning} />
      {total !== undefined && (
        <section class="card hero">
          <small class="quiet">{word.homeTotal}</small>
          <b class="total">{plain(total)}</b>
        </section>
      )}
      {(gain !== undefined || todayChange !== undefined) && (
        <section class="cells">
          {gain !== undefined && (
            <Cell
              label={word.homeGain}
              amount={withSign(gain)}
              amountTone={tone(gain)}
              rate={ratio(returnRate, language)}
            />
          )}
          {todayChange !== undefined && (
            <Cell
              label={word.homeToday}
              amount={withSign(todayChange)}
              amountTone={tone(todayChange)}
              rate={ratio(todayRate, language)}
            />
          )}
        </section>
      )}
      <ChartPlace language={language} map={figures.map} />
      <HomeRows
        language={language}
        base={base}
        figures={figures.rows}
        go={go}
      />
      <Foot language={language} sheet={sheet} />
    </>
  );
}
