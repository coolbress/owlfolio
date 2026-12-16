// The holdings now held, under Home's totals (#173): a closed row says name,
// value, gain with its rate and weight; tapped, it opens in place with the
// figures the sheet already has. One row is open at a time. Every figure is one
// cell of the block; a cell with no value is a dash, never 0.
import { useEffect, useState } from "preact/hooks";
import {
  currencySign,
  formatDate,
  formatNumber,
  formatPercent,
} from "./format";
import {
  type Figure,
  type Holding,
  ORDERS,
  type Order,
  ordered,
  unpriced,
} from "./holdings";
import { holdingWords } from "./holdingWords";
import { money, signed } from "./homeFigures";
import type { PriceKept } from "./priceKept";
import { plainForm, readAs } from "./trade";
import { tradeWords } from "./tradeWords";
import { type PriceDone, type PriceSave, readPrice } from "./typedPrice";
import { type Language, words } from "./words";

// The typed price's field: the text, a save under way, what the last said,
// and `from`, the sheet's price (as the field writes it) when the text was
// set by the app: once the sheet reads otherwise, the field follows it. Text
// typed, or kept after a save that wrote nothing, has no `from`.
export type PriceState = {
  text: string;
  from?: string;
  busy?: true;
  said?: PriceDone;
  // Put back after a sign-in (#375): said so until typing or a press of Save.
  restored?: true;
};

// The text to keep over a sign-in (#375): typed and not saved, as typed. A
// field set by the app, saved or cleared holds the sheet's: nothing to keep.
export const typedKept = (
  code: string,
  { text, from }: PriceState,
): PriceKept | undefined =>
  from === undefined && text !== "" ? { code, text } : undefined;

// What the field shows, the sheet's price as last read being `sheetText`.
export const fieldText = (state: PriceState, sheetText: string) =>
  state.from !== undefined && sheetText !== state.from ? sheetText : state.text;

// A press of Save, from the field's state to the one after it; `busy` is
// told the state while it saves. Saved or cleared, the field shows what was
// saved until the read after it brings the sheet's: no blank in between.
// Changed on the sheet, it shows the price now. Any other answer wrote
// nothing, or may not have: the text typed stays, to press again, and a
// field never typed in still follows the sheet.
export async function pressSave(
  state: PriceState,
  sheetText: string,
  code: string,
  save: PriceSave,
  busy: (state: PriceState) => void,
): Promise<PriceState> {
  const text = fieldText(state, sheetText);
  const price = readPrice(text);
  if (state.busy || typeof price === "string") return state;
  busy({ ...state, text, busy: true });
  const said = await save(code, price);
  switch (said.state) {
    case "saved":
    case "cleared":
      return { text, from: sheetText, said };
    case "changed": {
      const now = typeof said.price === "number" ? plainForm(said.price) : "";
      return { text: now, from: sheetText, said };
    }
    default:
      // A field the app had set keeps following the sheet: only text typed
      // stays put.
      return state.from === undefined
        ? { text, said }
        : { text, from: sheetText, said };
  }
}

// The field with `text` typed in it: a save under way stays under way (#426).
export const typedOver = (now: PriceState, text: string): PriceState => ({
  text,
  ...(now.busy && { busy: true }),
});

// The field once the save of `sent` is over, `after` being what pressSave came
// to. Another text typed meanwhile stays, and is not saved: nothing says
// "Saved" beside it, while a save that wrote nothing is still said (#426).
export function settled(
  now: PriceState,
  sent: string,
  after: PriceState,
): PriceState {
  if (now.text === sent) return after;
  const { said } = after;
  return said && said.state !== "saved" && said.state !== "cleared"
    ? { text: now.text, said }
    : { text: now.text };
}

// What a save came to, in a sentence; none for a sheet of another version,
// which the read after it turns to that screen. `inCode` writes a price as the
// sentence decided says it: `71,000 KRW`, the number and the currency's code.
function priceSaid(
  language: Language,
  said: PriceDone,
  inCode: (n: number) => string,
): string | undefined {
  const word = holdingWords[language];
  switch (said.state) {
    case "changed":
      return word.changed(
        typeof said.price === "number" ? inCode(said.price) : undefined,
      );
    case "formula":
      return word.formula(said.cells.join(", "));
    case "badZone":
      return word.badZone(said.zone);
    case "saving":
      return word.busySaving;
    case "busy":
    case "unreachable":
      return words[language][said.state];
    case "other":
      return undefined;
    default:
      return word[said.state];
  }
}

// Whether the field stays on a holding that has a quote and no typed price
// (#445): while it holds text typed, or an answer is shown, until the row is
// closed. A cleared price is the exception: its field goes with the next read.
export const keepsField = ({ from, said }: PriceState) =>
  from === undefined || (said !== undefined && said.state !== "cleared");

// Under the price of a holding with no quote or a typed price (#174).
function PriceField({
  language,
  holding: h,
  save,
  start,
  typed,
  keep,
}: {
  language: Language;
  holding: Holding;
  save: PriceSave;
  start?: PriceState | undefined;
  typed?: ((kept: PriceKept | undefined) => void) | undefined;
  keep: (unsaved: boolean) => void;
}) {
  const word = holdingWords[language];
  // The sheet's typed price as the field writes it; none with no quote.
  const sheetText = h.manual && h.price !== null ? plainForm(h.price) : "";
  const [state, setState] = useState<PriceState>(
    start ?? { text: sheetText, from: sheetText },
  );
  // Set by the app, the field follows the sheet's price as last read: a read
  // after a save, a pull or a change on the sheet moves it, and it takes that
  // price as its own. Text typed is never replaced.
  const text = fieldText(state, sheetText);
  useEffect(() => {
    setState((now) =>
      now.from !== undefined && now.from !== sheetText && !now.busy
        ? { ...now, text: sheetText, from: sheetText }
        : now,
    );
  }, [sheetText, state.from, state.busy]);
  // The text typed and not saved, told the app while the field is open.
  useEffect(() => {
    typed?.(typedKept(h.code, state));
    return () => typed?.(undefined);
  }, [typed, h.code, state]);
  // Text of the person's own, not the sheet's, keeps the field on its row;
  // so does an answer shown until the row is closed, a cleared price apart:
  // its field goes with the read after it. Decided 2026-12-14 (#445).
  const unsaved = state.from === undefined;
  const held = keepsField(state);
  useEffect(() => {
    keep(held);
    return () => keep(false);
  }, [keep, held]);
  const read = readPrice(text);
  const problem = typeof read === "string" ? read : undefined;
  // How the text was read, as the add-a-trade form says it, when it differs
  // from what was typed: `1,500` is 1500, so a price is never saved misread.
  const readAsText = problem ? undefined : readAs(text);
  const id = `price-${h.code}`;
  const inCode = (n: number) =>
    h.currency === undefined
      ? formatNumber(n, language)
      : `${formatNumber(n, language)} ${h.currency}`;
  async function press() {
    const after = await pressSave(state, sheetText, h.code, save, setState);
    setState((now) => settled(now, text, after));
  }
  const sentence = state.said
    ? priceSaid(language, state.said, inCode)
    : state.restored && !state.busy && word.restored;
  return (
    <dd class="price-field">
      <label for={id}>{word.field(h.currency)}</label>
      <span>
        <input
          id={id}
          type="text"
          inputMode="decimal"
          value={text}
          onInput={(e) => {
            const { value } = e.currentTarget;
            setState((now) => typedOver(now, value));
          }}
          {...(problem && {
            "aria-invalid": true,
            "aria-describedby": `${id}-note`,
          })}
          {...(readAsText && { "aria-describedby": `${id}-read` })}
        />
        <button
          type="button"
          disabled={state.busy || problem !== undefined}
          aria-busy={state.busy}
          onClick={press}
        >
          {state.busy ? word.saving : word.save}
        </button>
      </span>
      {readAsText && (
        <p class="quiet" role="status" id={`${id}-read`}>
          {tradeWords[language].readAs(readAsText)}
        </p>
      )}
      {problem && (
        <p class="problem" role="alert" id={`${id}-note`}>
          {word[problem]}
        </p>
      )}
      {/* A failed save is said also beside a text typed since, no price. */}
      {sentence && (!problem || (state.said && unsaved)) && (
        <p
          {...(["saved", "cleared", undefined].includes(state.said?.state)
            ? { class: "quiet", role: "status" }
            : { class: "problem", role: "alert" })}
        >
          {sentence}
        </p>
      )}
    </dd>
  );
}

// A tap on the open row closes it; a tap on another opens that one instead.
export const toggled = (open: string | undefined, code: string) =>
  open === code ? undefined : code;

// A holding with no quote or a typed price takes a price (#174).
const hasField = (h: Holding) => h.noQuote || !!h.manual;

const tone = (n: Figure) =>
  n === null || n === 0 ? undefined : n > 0 ? "up" : "down";

function Row({
  language,
  base,
  holding: h,
  open,
  toggle,
  save,
  start,
  typed,
  table,
}: {
  language: Language;
  base: string;
  holding: Holding;
  table?: boolean | undefined;
  open: boolean;
  toggle: () => void;
  save?: PriceSave | undefined;
  start?: PriceState | undefined;
  typed?: ((kept: PriceKept | undefined) => void) | undefined;
}) {
  // A price cleared on a holding with a quote takes its field away, but not
  // from under text typed and not saved (#426).
  // A field put back after a sign-in (#445) starts held, and lets go by itself.
  const [unsaved, keep] = useState(!!start?.restored);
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
  const percent = (n: Figure, plus = false, digits = 1) =>
    n === null ? dash : formatPercent(n, language, plus, digits);
  // In the table the column's title names the sign, so the amount carries none;
  // its digits are those money() writes.
  const bare = (n: Figure) => {
    if (n === null) return dash;
    const sign =
      base === "KRW" || base === "USD" ? currencySign(base, language) : base;
    return money(n, base, language).replace(sign, "").trim();
  };
  // A percent that shows as zero takes no colour.
  const tint = (n: Figure, digits: number) =>
    tone(n === null ? n : Math.round(n * 10 ** (digits + 2)));
  // A column's title, heard by a screen reader before its figure.
  const said = (title: string) => <span class="sr">{title} </span>;
  // With no price the sheet's value 0, weight 0 and rate -100% are stand-ins:
  // the table shows dashes, which a screen reader passes over, hearing "No
  // quote" once beside the name. Home's list keeps the sheet's own mark.
  const noPrice = table ? unpriced(h) : h.noQuote;
  const blank = table && noPrice;
  const noToday = blank && h.today === null;
  return (
    <li>
      <button
        type="button"
        class="holding"
        aria-expanded={open}
        onClick={toggle}
      >
        {table ? (
          <>
            <span class="name">
              <b>{h.name}</b>
              {noPrice && <span class="mark">{word.noQuote}</span>}
            </span>
            <span aria-hidden={blank || undefined}>
              {said(word.columns.weight)}
              {blank ? dash : percent(h.weight)}
            </span>
            <span aria-hidden={blank || undefined}>
              {said(word.columns.value(currencySign(base, language)))}
              {blank ? dash : bare(h.value)}
            </span>
            <span class={tint(h.today, 2)} aria-hidden={noToday || undefined}>
              {said(word.columns.today)}
              {percent(h.today, true, 2)}
            </span>
            <span
              class={blank ? undefined : tint(h.rate, 1)}
              aria-hidden={blank || undefined}
            >
              {said(word.columns.rate)}
              {blank ? dash : percent(h.rate, true)}
            </span>
          </>
        ) : (
          <>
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
              <span>{word.weight(percent(h.weight))}</span>
            </span>
            {h.noQuote && <span class="mark">{word.noQuote}</span>}
          </>
        )}
      </button>
      {open && (
        <dl class="opened">
          {/* The closed row of the table shows the gain's rate alone. */}
          {table && (
            <>
              <dt>{word.gain}</dt>
              <dd class={blank ? undefined : tone(h.gain)}>
                {blank || h.gain === null
                  ? dash
                  : signed(h.gain, base, language)}
              </dd>
            </>
          )}
          <dt>{word.quantity}</dt>
          <dd>
            {h.quantity === null ? dash : formatNumber(h.quantity, language)}
          </dd>
          <dt>{word.average}</dt>
          <dd>{own(h.average)}</dd>
          <dt>{word.price}</dt>
          <dd>
            {/* No quote: the 0 is the sheet's stand-in for an unknown price. */}
            {noPrice ? dash : own(h.price)}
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
          {save && (hasField(h) || unsaved) && (
            <PriceField
              language={language}
              holding={h}
              save={save}
              start={start}
              typed={typed}
              keep={keep}
            />
          )}
          <dt>{word.today}</dt>
          <dd class={tint(h.today, table ? 2 : 1)}>
            {percent(h.today, true, table ? 2 : 1)}
          </dd>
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

// The table's order buttons, named as one group; no state of its own, so a
// test can press them.
export function OrderButtons({
  language,
  by,
  choose,
}: {
  language: Language;
  by: Order;
  choose: (order: Order) => void;
}) {
  const word = holdingWords[language];
  return (
    // A fieldset is a group by itself.
    <fieldset class="sorting" aria-label={word.sortBy}>
      {ORDERS.map((order) => (
        <button
          key={order}
          type="button"
          aria-pressed={order === by}
          onClick={() => choose(order)}
        >
          {word.orders[order]}
        </button>
      ))}
    </fieldset>
  );
}

export function Holdings({
  language,
  base,
  holdings,
  opened,
  save,
  start,
  typed,
  restored,
  table,
  sortedBy = "weight",
}: {
  language: Language;
  base: string;
  holdings: Holding[];
  // The holdings screen's table with its order buttons (#505); Home's list
  // has neither.
  table?: boolean;
  // The row open to begin with (for a test; a person opens one by tapping).
  opened?: string;
  // The order to begin with (for a test; a person picks one by a button).
  sortedBy?: Order;
  // Absent while the sheet cannot be written: no price field shows.
  save?: PriceSave | undefined;
  // The open row's price field to begin with (for a test).
  start?: PriceState;
  // Told the text typed and not saved; a price kept over a sign-in (#375).
  typed?: ((kept: PriceKept | undefined) => void) | undefined;
  restored?: PriceKept | undefined;
}) {
  // A kept price opens its holding's row and starts its field with the text,
  // until a tap on a row; a row the person opened first is left as it is.
  // Decided 2026-12-11: a kept price whose row is gone is dropped unsaid.
  // Decided 2026-12-14 (#445): one whose holding has a quote gets its field
  // back too, with the text, so that "What you typed is kept." is true.
  const [tapped, setTapped] = useState(false);
  const back = tapped ? undefined : restored;
  const reopen = holdings.some((h) => h.code === back?.code)
    ? back?.code
    : undefined;
  const [open, setOpen] = useState<string | undefined>(
    opened ?? (save && reopen),
  );
  // Given after the list showed, as when the step back was not taken.
  useEffect(() => {
    if (save && reopen) setOpen(reopen);
  }, [save, reopen]);
  const [by, setBy] = useState<Order>(sortedBy);
  if (holdings.length === 0) return null;
  const word = holdingWords[language];
  const { columns } = word;
  return (
    <section class={table ? "holding-table" : undefined}>
      {table ? (
        <>
          <OrderButtons language={language} by={by} choose={setBy} />
          {/* Each cell says its own column to a screen reader. */}
          <div class="titles quiet" aria-hidden="true">
            <span>{columns.name}</span>
            <span>{columns.weight}</span>
            <span>{columns.value(currencySign(base, language))}</span>
            <span>{columns.today}</span>
            <span>{columns.rate}</span>
          </div>
          <p class="quiet note">{word.weightNote}</p>
        </>
      ) : (
        <h2 class="band">{word.title}</h2>
      )}
      <ul class="holdings">
        {(table ? ordered(holdings, by) : holdings).map((holding) => (
          <Row
            key={holding.code}
            language={language}
            base={base}
            holding={holding}
            open={open === holding.code}
            toggle={() => {
              setTapped(true);
              setOpen(toggled(open, holding.code));
            }}
            save={save}
            start={
              reopen === holding.code && back
                ? { text: back.text, restored: true }
                : start
            }
            typed={typed}
            table={table}
          />
        ))}
      </ul>
    </section>
  );
}
