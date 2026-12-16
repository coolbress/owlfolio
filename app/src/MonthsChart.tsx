// The gains screen's monthly columns (#505): no scale and no grid, one floor
// line, and the sheet's amounts above the largest month and this month.
import { useLayoutEffect, useRef, useState } from "preact/hooks";
import { gainWords } from "./gainWords";
import { money, type SectionFigures } from "./homeFigures";
import { incomeSaid } from "./rowPictures";
import { type Language, words } from "./words";

// Room for two lines of amounts above the tallest column, then the columns.
const TOP = 36;
const PLOT = 120;
const FLOOR = TOP + PLOT;
const LINE = 16;
// The months named under the floor, as the drawing has them.
const NAMED = [0, 2, 5, 8, 11];

// Whether the largest month's amount, on the left, reaches this month's: the
// two as drawn, with their rims between them.
type Span = { left: number; right: number };
export const meet = (largest?: Span, now?: Span) =>
  !!largest && !!now && largest.right + 4 > now.left;

export function MonthsChart({
  language,
  base,
  sign,
  months,
}: {
  language: Language;
  base: string;
  sign: string;
  months: NonNullable<SectionFigures["months"]>;
}) {
  const word = gainWords[language];
  const largestText = useRef<SVGTextElement>(null);
  const nowText = useRef<SVGTextElement>(null);
  const [meeting, setMeeting] = useState(false);
  // How wide the amounts are is known once drawn, and against the screen's.
  useLayoutEffect(() => {
    const measure = () =>
      setMeeting(
        meet(
          largestText.current?.getBoundingClientRect(),
          nowText.current?.getBoundingClientRect(),
        ),
      );
    measure();
    window.addEventListener("resize", measure);
    return () => window.removeEventListener("resize", measure);
  });
  const incomes = months.map((m) => m.income ?? 0);
  // With no number there is nothing to say of the months; "none" is said of
  // twelve zeros alone.
  const unread = months.every((m) => m.income === null);
  if (unread || months.every((m) => m.income === 0)) {
    return (
      <p class="gain-months-none">
        {unread ? words[language].noValue : word.noMonths}
      </p>
    );
  }
  const most = Math.max(0, ...incomes);
  const now = months.length - 1;
  const best = most > 0 ? incomes.lastIndexOf(most) : -1;
  // A month of 0 or less has no column; a small one still shows.
  const tops = incomes.map(
    (n) => FLOOR - (n > 0 ? Math.max(2, (n / most) * PLOT) : 0),
  );
  const slot = 100 / months.length;
  // Text at either end keeps inside the picture.
  const place = (i: number) =>
    i < 2
      ? { x: `${(i + 0.2) * slot}%`, "text-anchor": "start" }
      : i > now - 2
        ? { x: `${(i + 0.8) * slot}%`, "text-anchor": "end" }
        : { x: `${(i + 0.5) * slot}%`, "text-anchor": "middle" };
  const amount = (i: number, y: number, ref: typeof nowText) => {
    const income = months[i]?.income ?? null;
    return (
      <text ref={ref} class="month-amount" y={y} {...place(i)}>
        {income === null
          ? word.none
          : money(income, base, language).replace(sign, "").trim()}
      </text>
    );
  };
  const nowTop = tops[now] ?? FLOOR;
  // Two amounts that would run into each other take the two lines above the
  // tallest column, so neither hides its top.
  const two = best >= 0 && best !== now;
  const stacked = two && meeting && nowTop - TOP < LINE;
  const nowY = (stacked ? TOP : nowTop) - 4;
  const name = new Intl.DateTimeFormat(language, {
    month: "short",
    timeZone: "UTC",
  });
  return (
    <>
      <p class="gain-legend" aria-hidden="true">
        <span class="now">{word.now}</span>
        <span>{word.past}</span>
      </p>
      <svg
        class="chart"
        width="100%"
        height={FLOOR + 22}
        role="img"
        aria-label={incomeSaid(months, base, language)}
      >
        {tops.map((top, i) => (
          <rect
            key={months[i]?.month}
            class={i === now ? "month-now" : undefined}
            x={`${(i + 0.2) * slot}%`}
            width={`${0.6 * slot}%`}
            y={top}
            height={FLOOR - top}
          />
        ))}
        <line x1="0" x2="100%" y1={FLOOR} y2={FLOOR} />
        {two && amount(best, stacked ? nowY - LINE : TOP - 4, largestText)}
        {amount(now, nowY, nowText)}
        {NAMED.map((i) => {
          const month = Number(months[i]?.month.slice(5));
          // Text that is no month number is left unnamed, not read as one.
          return (
            Number.isInteger(month) &&
            month >= 1 &&
            month <= 12 && (
              <text key={i} class="month-name" y={FLOOR + LINE} {...place(i)}>
                {name.format(Date.UTC(2000, month - 1))}
              </text>
            )
          );
        })}
      </svg>
    </>
  );
}
