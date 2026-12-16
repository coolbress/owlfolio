// The watch screen (#505), as docs/design/app-detail-watch.png draws it: the
// signals with a tag each, then Home's map of today. The signals' words and the
// day's amount are the sheet's; the app counts the lines it draws.
import { TodayMap } from "./ChartPlace";
import { currencySign } from "./format";
import { type Home, signed } from "./homeFigures";
import { watchWords } from "./watchWords";
import { type Language, words } from "./words";

const CODES = [1, 2, 3] as const;
const TONES = { 1: "warn", 2: "note", 3: "good" } as const;

export function WatchScreen({
  language,
  figures,
}: {
  language: Language;
  figures: Home;
}) {
  const word = watchWords[language];
  const { base, signals, map, todayChange } = figures;
  // The title names the sign, so the amount carries none.
  const sign =
    base === "KRW" || base === "USD" ? currencySign(base, language) : base;
  return (
    <>
      {!!signals?.length && (
        <section class="watch-list">
          <h2 class="band">
            {words[language].rowWatch}
            <span class="watch-counts">
              {CODES.map((code) => (
                <span key={code}>
                  {word[TONES[code]]}{" "}
                  {signals.filter((s) => s.code === code).length}
                </span>
              ))}
            </span>
          </h2>
          <ul>
            {signals.map((s) => (
              <li class="watch-line" key={s.at}>
                {s.code ? (
                  <span class={`watch-tag ${TONES[s.code]}`}>
                    {word[TONES[s.code]]}
                  </span>
                ) : (
                  <span />
                )}
                <p class="watch-said">
                  {s.label && <b>{s.label}</b>} {s.sentence}
                </p>
              </li>
            ))}
          </ul>
        </section>
      )}
      {map && (map.holdings.length > 0 || map.cash !== undefined) && (
        <section class="watch-map">
          <h2 class="band">
            {word.map(sign)}
            {todayChange !== undefined && (
              <span class="watch-today">
                {word.today(
                  todayChange === null
                    ? "–"
                    : signed(todayChange, base, language)
                        .replace(sign, "")
                        .trim(),
                )}
              </span>
            )}
          </h2>
          <TodayMap language={language} map={map} />
        </section>
      )}
    </>
  );
}
