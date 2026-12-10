// The holdings now held, under Home's totals (#173): a closed row says name,
// value, gain with its rate and weight; tapped, it opens in place with the
// figures the sheet already has. One row is open at a time. Every figure is one
// cell of the block; a cell with no value is a dash, never 0.
import { useState } from "preact/hooks";
import { formatDate, formatNumber, formatPercent } from "./format";
import type { Figure, Holding } from "./holdings";
import { holdingWords } from "./holdingWords";
import { money, signed } from "./homeFigures";
import type { Language } from "./words";

// A tap on the open row closes it; a tap on another opens that one instead.
export const toggled = (open: string | undefined, code: string) =>
  open === code ? undefined : code;

const tone = (n: Figure) =>
  n === null || n === 0 ? undefined : n > 0 ? "up" : "down";

function Row({
  language,
  base,
  holding: h,
  open,
  toggle,
}: {
  language: Language;
  base: string;
  holding: Holding;
  open: boolean;
  toggle: () => void;
}) {
  const word = holdingWords[language];
  const dash = word.none;
  // The code's own currency, named beside a price or an average cost.
  const own = (n: Figure) => {
    if (n === null) return dash;
    if (h.currency === undefined) return formatNumber(n, language);
    const text = money(n, h.currency, language);
    // Another code is written with its code already; a sign alone is named.
    return h.currency === "KRW" || h.currency === "USD"
      ? `${text} ${h.currency}`
      : text;
  };
  const percent = (n: Figure, plus = false) =>
    n === null ? dash : formatPercent(n, language, plus);
  return (
    <li>
      <button
        type="button"
        class="holding"
        aria-expanded={open}
        onClick={toggle}
      >
        <span class="line">
          <b>{h.name}</b>
          <span>
            {h.value === null ? dash : money(h.value, base, language)}
          </span>
        </span>
        <span class="line quiet">
          <span class={tone(h.gain)}>
            {h.gain === null ? dash : signed(h.gain, base, language)}{" "}
            {percent(h.rate, true)}
          </span>
          <span>
            {word.weight} {percent(h.weight)}
          </span>
        </span>
        {h.noQuote && <span class="mark">{word.noQuote}</span>}
      </button>
      {open && (
        <dl class="opened">
          <dt>{word.quantity}</dt>
          <dd>
            {h.quantity === null ? dash : formatNumber(h.quantity, language)}
          </dd>
          <dt>{word.average}</dt>
          <dd>{own(h.average)}</dd>
          <dt>{word.price}</dt>
          <dd>
            {/* No quote: the 0 is the sheet's stand-in for an unknown price. */}
            {h.noQuote ? dash : own(h.price)}
            {h.manual && (
              <small class="quiet">
                {" "}
                {word.manual(
                  h.manual.day === undefined
                    ? undefined
                    : formatDate(h.manual.day),
                )}
              </small>
            )}
          </dd>
          <dt>{word.today}</dt>
          <dd class={tone(h.today)}>{percent(h.today, true)}</dd>
          <dt>{word.realised}</dt>
          <dd class={tone(h.realised)}>
            {h.realised === null ? dash : signed(h.realised, base, language)}
          </dd>
          <dt>{word.income}</dt>
          <dd>{h.income === null ? dash : money(h.income, base, language)}</dd>
        </dl>
      )}
    </li>
  );
}

export function Holdings({
  language,
  base,
  holdings,
  opened,
}: {
  language: Language;
  base: string;
  holdings: Holding[];
  // The row open to begin with (for a test; a person opens one by tapping).
  opened?: string;
}) {
  const [open, setOpen] = useState<string | undefined>(opened);
  if (holdings.length === 0) return null;
  return (
    <section>
      <h2>{holdingWords[language].title}</h2>
      <ul class="holdings">
        {holdings.map((holding) => (
          <Row
            key={holding.code}
            language={language}
            base={base}
            holding={holding}
            open={open === holding.code}
            toggle={() => setOpen(toggled(open, holding.code))}
          />
        ))}
      </ul>
    </section>
  );
}
