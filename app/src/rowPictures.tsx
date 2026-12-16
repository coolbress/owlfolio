// The tiny pictures of two section rows (#503): the class shares as one band,
// and the twelve months' income as columns. Each takes only the room the row's
// words and figure leave, and is left out of sight where that is too little:
// its box wraps it under, cut off (style.css).
import type { ComponentChildren } from "preact";
import { money, type SectionFigures } from "./homeFigures";
import { type Language, words } from "./words";

// What a picture of the months says to a screen reader.
export function incomeSaid(
  months: NonNullable<SectionFigures["months"]>,
  base: string,
  language: Language,
) {
  const word = words[language];
  return word.pictureIncome(
    months
      .map(({ month, income }) => {
        const said =
          income === null ? word.noValue : money(income, base, language);
        return `${month} ${said}`;
      })
      .join(", "),
  );
}

// The last column is this month, "now": amber.
function Picture({
  label,
  height,
  children,
}: {
  label: string;
  height: number;
  children: ComponentChildren;
}) {
  return (
    <span class="row-picture">
      <svg
        class="chart"
        width="64"
        height={height}
        role="img"
        aria-label={label}
      >
        {children}
      </svg>
    </span>
  );
}

// The fills of style.css, `.share-0` up: an eighth part repeats the first.
export const FILLS = 7;

// The band's parts across the whole width; the holdings screen draws them too.
export function bandParts(shares: number[]) {
  const whole = shares.reduce((sum, share) => sum + share, 0);
  // A very small part keeps a width that shows beside the gaps: 1/20th.
  const drawn = shares.map((share) => Math.max(share / whole, 0.05));
  const total = drawn.reduce((sum, share) => sum + share, 0);
  let before = 0;
  return drawn.map((share, i) => {
    const x = before;
    before += share;
    return (
      <rect
        key={i}
        class={`share-part share-${i % FILLS}`}
        x={`${(x / total) * 100}%`}
        width={`${(share / total) * 100}%`}
        height="100%"
      />
    );
  });
}

export function ClassBand({
  shares,
  label,
}: {
  shares: number[];
  label: string;
}) {
  return (
    <Picture label={label} height={10}>
      {bandParts(shares)}
    </Picture>
  );
}

const TALL = 22;

export function MonthColumns({
  values,
  label,
}: {
  values: number[];
  label: string;
}) {
  const most = Math.max(...values);
  return (
    <Picture label={label} height={TALL}>
      {values.map((value, i) => {
        // A month with nothing has no column; a small one still shows.
        const tall = value > 0 ? Math.max(2, (value / most) * TALL) : 0;
        return (
          <rect
            key={i}
            class={
              i === values.length - 1
                ? "month-column month-now"
                : "month-column"
            }
            x={(i * 64) / values.length}
            y={TALL - tall}
            width={64 / values.length - 1.5}
            height={tall}
          />
        );
      })}
    </Picture>
  );
}
