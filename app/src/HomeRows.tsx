// Home's four section rows (#502): a title, a small caption and one figure each,
// all read from the sheet. The screens they open (#505, #506) are not built yet,
// so a row is not a link. A name the sheet lacks leaves its figure or caption
// empty; the row stays.

import { formatPercent } from "./format";
import { money, ratio, type SectionFigures } from "./homeFigures";
import { ClassBand, MonthColumns } from "./rowPictures";
import { type Language, words } from "./words";

export function HomeRows({
  language,
  base,
  figures,
}: {
  language: Language;
  base: string;
  figures: SectionFigures;
}) {
  const word = words[language];
  const { twr, benchmark, held, topClass, twelve, warns, warnLine } = figures;
  const { classes, months } = figures;
  const rate = ratio(twr, language);
  return (
    <ul class="rows">
      <li>
        <span>
          <b>{word.rowReturn}</b>
          {/* Stays on a small screen: it says the figure's years, and that it
              is not yet set against the benchmark. */}
          {twr !== undefined && (
            <small class="quiet">{word.rowReturnNote(benchmark)}</small>
          )}
        </span>
        {twr !== undefined && (
          <span class={`fig ${rate?.tone ?? ""}`.trim()}>
            {rate?.text ?? word.noValue}
          </span>
        )}
      </li>
      <li>
        <span>
          <b>{word.rowHoldings}</b>
          {topClass && (
            <small class="quiet fold">
              {topClass.name} {formatPercent(topClass.share, language)}
            </small>
          )}
        </span>
        {classes && (
          <ClassBand
            shares={classes.map((c) => c.share)}
            label={word.pictureClasses(
              classes
                .map((c) => `${c.name} ${formatPercent(c.share, language)}`)
                .join(", "),
            )}
          />
        )}
        {held !== undefined && <span class="fig">{word.rowHeld(held)}</span>}
      </li>
      {/* On a small screen or large text this row goes under the others. */}
      <li class="row-gains">
        <span>
          <b>{word.rowGains}</b>
          {/* Stays too: the figure is the dividends, not the gain. */}
          {twelve !== undefined && (
            <small class="quiet">{word.rowTwelve}</small>
          )}
        </span>
        {months && (
          <MonthColumns
            values={months.map((m) => m.income ?? 0)}
            label={word.pictureIncome(
              months
                .map(({ month, income }) => {
                  const said =
                    income === null
                      ? word.noValue
                      : money(income, base, language);
                  return `${month} ${said}`;
                })
                .join(", "),
            )}
          />
        )}
        {twelve !== undefined && (
          <span class="fig">
            {twelve === null ? word.noValue : money(twelve, base, language)}
          </span>
        )}
      </li>
      <li>
        <span>
          <b>{word.rowWatch}</b>
          {warnLine && <small class="quiet fold">{warnLine}</small>}
        </span>
        {warns !== undefined && (
          <span class={warns > 0 ? "fig warn" : "fig"}>
            {word.rowWarns(warns)}
          </span>
        )}
      </li>
    </ul>
  );
}
