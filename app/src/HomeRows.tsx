// Home's four section rows (#502): a title, a small caption and one figure each,
// all read from the sheet. Three open their screen (#505); the return row's is
// not built yet (#506), so it is no link and only keeps the arrow's room. A name
// the sheet lacks leaves its figure or caption empty; the row stays.

import type { DetailScreen } from "./Detail";
import { formatPercent } from "./format";
import { money, ratio, type SectionFigures } from "./homeFigures";
import { ClassBand, MonthColumns } from "./rowPictures";
import { type Language, words } from "./words";

type Go = (to: DetailScreen) => void;

// The title is the link, and names it; its touch area is the whole row
// (style.css). The frame takes the step, so "back" knows it.
function Title({ to, go, text }: { to: DetailScreen; go: Go; text: string }) {
  return (
    <b>
      <a
        href={`#/${to}`}
        onClick={(event) => {
          if (event.metaKey || event.ctrlKey || event.shiftKey) return;
          event.preventDefault();
          go(to);
        }}
      >
        {text}
      </a>
    </b>
  );
}

const arrow = (
  <svg class="go" viewBox="7 4 11 16" aria-hidden="true">
    <path d="M9 5l7 7-7 7" />
  </svg>
);

// The room a figure takes, in the mono font's `ch`: a Korean letter is wider.
const room = (text: string) =>
  [...text].reduce((n, c) => n + (c > "⹿" ? 1.7 : 1), 0);

export function HomeRows({
  language,
  base,
  figures,
  go,
}: {
  language: Language;
  base: string;
  figures: SectionFigures;
  go: Go;
}) {
  const word = words[language];
  const { twr, benchmark, held, topClass, twelve, warns, warnLine } = figures;
  const { classes, months } = figures;
  const rate = ratio(twr, language);
  const heldText = held === undefined ? "" : word.rowHeld(held);
  const twelveText =
    twelve === undefined
      ? ""
      : twelve === null
        ? word.noValue
        : money(twelve, base, language);
  // The two pictured rows give their figures one width, so that the pictures
  // line up in one column, as the drawing has them.
  const figureRoom = Math.max(room(heldText), room(twelveText));
  return (
    <ul class="rows" style={`--figures:${figureRoom}ch`}>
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
        <span class="go" />
      </li>
      <li>
        <span>
          <Title to="holdings" go={go} text={word.rowHoldings} />
          {topClass && (
            <small class="quiet fold">
              {topClass.name} {formatPercent(topClass.share, language)}
            </small>
          )}
        </span>
        {classes && (
          <ClassBand
            shares={classes.flatMap((c) => (c.share > 0 ? [c.share] : []))}
            label={word.pictureClasses(
              classes
                .filter((c) => c.share > 0)
                .map((c) => `${c.name} ${formatPercent(c.share, language)}`)
                .join(", "),
            )}
          />
        )}
        {heldText && <span class="fig">{heldText}</span>}
        {arrow}
      </li>
      {/* On a small screen or large text this row goes under the others. */}
      <li class="row-gains">
        <span>
          <Title to="gains" go={go} text={word.rowGains} />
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
        {twelveText && <span class="fig">{twelveText}</span>}
        {arrow}
      </li>
      <li>
        <span>
          <Title to="watch" go={go} text={word.rowWatch} />
          {warnLine && <small class="quiet fold">{warnLine}</small>}
        </span>
        {warns !== undefined && (
          <span class={warns > 0 ? "fig warn" : "fig"}>
            {word.rowWarns(warns)}
          </span>
        )}
        {arrow}
      </li>
    </ul>
  );
}
