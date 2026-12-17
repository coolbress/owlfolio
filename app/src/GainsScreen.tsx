// The gains screen (#505), as docs/design/app-detail-gains.png draws it: what
// was made and its yearly return, then where it came from, one bar a part from
// a zero line they share, and each month's dividends and interest. Every figure
// is the sheet's; the bars' and columns' lengths alone are worked out here.
import { currencySign, formatPercent } from "./format";
import { gainWords } from "./gainWords";
import { type Amount, type Home, money, signed } from "./homeFigures";
import { MonthsChart } from "./MonthsChart";
import { type Language, words } from "./words";

// Where each bar begins and ends, in percent of the track: all share one zero,
// and a part below it runs left.
export function barsFrom(amounts: Amount[]) {
  const values = amounts.map((n) => n ?? 0);
  const least = Math.min(0, ...values);
  const span = Math.max(0, ...values) - least || 1;
  const zero = ((0 - least) / span) * 100;
  return {
    zero,
    bars: values.map((n) => ({
      x: zero + (Math.min(n, 0) / span) * 100,
      width: (Math.abs(n) / span) * 100,
    })),
  };
}

export function GainsScreen({
  language,
  figures,
}: {
  language: Language;
  figures: Home;
}) {
  const word = gainWords[language];
  const { base, gain, returnRate, xirr, parts, months } = figures;
  const { netIn, track } = figures;
  // The titles name the sign, so the amounts carry none.
  const sign =
    base === "KRW" || base === "USD" ? currencySign(base, language) : base;
  const bare = (n: Amount) =>
    n === null ? word.none : signed(n, base, language).replace(sign, "").trim();
  // Home's rule (#468): zero, or zero as written, takes no colour.
  const tone = (n: number) =>
    money(n, base, language) === money(0, base, language)
      ? undefined
      : n > 0
        ? "up"
        : "down";
  const percent = (n: Amount, plus = false) =>
    n === null ? word.none : formatPercent(n, language, plus);
  // An amount that is no gain or fall: no plus, and no sign as the titles name it.
  const unsigned = (n: Amount) =>
    n === null ? word.none : money(n, base, language).replace(sign, "").trim();
  // Money in, with the rate over it where the sheet gives one (#505).
  const rate =
    typeof returnRate === "number" ? percent(returnRate, true) : undefined;
  const putIn =
    netIn !== undefined
      ? word.putIn(unsigned(netIn), rate)
      : rate && word.ofDeposits(rate);
  // The sheet's own two ways of counting money in.
  const counted =
    netIn !== undefined &&
    track &&
    words[language][track === "yes" ? "homeNetInCash" : "homeNetInStock"];
  const shared = parts.some((p) => p.share !== undefined);
  const { zero, bars } = barsFrom(parts.map((p) => p.amount));
  const { twelve } = figures.rows;
  return (
    <>
      {(gain !== undefined || xirr !== undefined) && (
        <div class="gain-tops">
          {gain !== undefined && (
            <div>
              <small class="quiet">{word.made(sign)}</small>
              <b class="gain-figure">{bare(gain)}</b>
              {putIn && <small class="quiet">{putIn}</small>}
              {counted && <small class="quiet">{counted}</small>}
            </div>
          )}
          {xirr !== undefined && (
            <div>
              <small class="quiet">{word.xirr}</small>
              <b class="gain-figure">{percent(xirr, true)}</b>
              <small class="quiet">{figures.xirrNote ?? word.xirrNote}</small>
            </div>
          )}
        </div>
      )}
      {parts.length > 0 && (
        <section class="gain-parts">
          <h2 class="band">
            {word.parts(sign)}
            {shared && <span class="gain-note">{word.shareNote}</span>}
          </h2>
          <ul>
            {parts.map((p, i) => (
              <li key={p.label}>
                <span>{p.label}</span>
                <svg class="chart" width="100%" height="24" aria-hidden="true">
                  <rect
                    class={tone(p.amount ?? 0)}
                    x={`${bars[i]?.x}%`}
                    width={`${bars[i]?.width}%`}
                    y="25%"
                    height="50%"
                  />
                  <line x1={`${zero}%`} x2={`${zero}%`} y1="0" y2="100%" />
                </svg>
                <span>{bare(p.amount)}</span>
                <small class="quiet">
                  {p.share !== undefined && percent(p.share)}
                </small>
              </li>
            ))}
            {gain !== undefined && (
              <li class="gain-total">
                <span>{word.total}</span>
                <span />
                <span>{bare(gain)}</span>
                <span />
              </li>
            )}
          </ul>
        </section>
      )}
      {(months || twelve !== undefined) && (
        <section class="gain-months">
          <h2 class="band">
            {word.months(sign)}
            {twelve !== undefined && (
              <span class="gain-note">{word.twelve(unsigned(twelve))}</span>
            )}
          </h2>
          {months && (
            <MonthsChart
              language={language}
              base={base}
              sign={sign}
              months={months}
            />
          )}
        </section>
      )}
    </>
  );
}
