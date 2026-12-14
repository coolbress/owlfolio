// The Trades screen (#178): every trade by date, newest first unless the phone
// keeps the other choice. It only sorts and names; a row tapped opens its trade
// (#179).
import {
  useEffect,
  useLayoutEffect,
  useMemo,
  useRef,
  useState,
} from "preact/hooks";
import { formatDate, formatNumber } from "./format";
import { money, type Values } from "./homeFigures";
import { tradeListWords } from "./tradeListWords";
import { type Cell, type Listed, readTrades, type Sorting } from "./trades";
import { tradeWords } from "./tradeWords";
import { type Language, words } from "./words";

const KEY = "owlfolio.tradeSorting";

// The order chosen on this phone. A browser set to block site data throws on
// any use of localStorage: the list is then newest first, and a choice is
// shown but not kept.
export function keptSorting(): Sorting {
  try {
    return localStorage.getItem(KEY) === "oldest" ? "oldest" : "newest";
  } catch {
    return "newest";
  }
}

export function keepSorting(sorting: Sorting): void {
  try {
    localStorage.setItem(KEY, sorting);
  } catch {
    // Not kept; still shown.
  }
}

// The rows drawn at once, more than a phone's screen holds; the rest follow a
// batch at a time, so a long list shows its top at once.
export const FIRST = 40;
const BATCH = 400;

// A figure as read: a number formatted, text as written, nothing for empty.
const figure = (n: Cell, language: Language, currency?: string) =>
  typeof n !== "number"
    ? (n ?? "")
    : currency
      ? money(n, currency, language)
      : formatNumber(n, language);

export function Row({
  trade: t,
  language,
  open,
}: {
  trade: Listed;
  language: Language;
  // Opens the trade; without it the row does nothing.
  open?: () => void;
}) {
  const quantity = figure(t.quantity, language);
  const lines = (
    <>
      <span class="line">
        <span>
          <b>{t.kind}</b> {t.code !== undefined && <span>{t.code}</span>}
        </span>
        <span>{figure(t.amount, language, t.currency)}</span>
      </span>
      <span class="line quiet">
        <span>
          {typeof t.date === "number" ? formatDate(t.date) : t.date}
          {t.account !== undefined && ` · ${t.account}`}
        </span>
        {quantity !== "" && (
          <span>
            {tradeWords[language].label.quantity} {quantity}
          </span>
        )}
      </span>
    </>
  );
  return (
    <li>
      {open ? (
        <button type="button" class="holding" onClick={open}>
          {lines}
        </button>
      ) : (
        lines
      )}
    </li>
  );
}

export function TradeList({
  language,
  values,
  add,
  open,
  hidden = false,
  sorting: given,
}: {
  language: Language;
  values: Values;
  // Opens add-a-trade.
  add: () => void;
  // Opens the trade on that row of the read; none while nothing can be written.
  open?: ((index: number) => void) | undefined;
  // A trade is open over the list: it stays as it was, unseen.
  hidden?: boolean;
  // The order to begin with (for a test; by default the one the phone keeps).
  sorting?: Sorting;
}) {
  const [sorting, setSorting] = useState<Sorting>(() => given ?? keptSorting());
  const [shown, setShown] = useState(FIRST);
  const list = useMemo(
    () => readTrades(values, sorting, language),
    [values, sorting, language],
  );
  const total = Array.isArray(list) ? list.length : 0;
  useEffect(() => {
    if (shown >= total) return;
    const next = setTimeout(() => setShown(shown + BATCH), 0);
    return () => clearTimeout(next);
  }, [shown, total]);
  // Where the list was left for a trade: the place tapped and how far down the
  // screen it was, since a row off screen has only a guessed height. The trade
  // shows from its top. The browser puts the page elsewhere after the app does,
  // so until the list is back it is told not to ("manual").
  const rows = useRef<HTMLUListElement>(null);
  const left = useRef<{ place: number; top: number } | undefined>(undefined);
  // The last row's when the one there is gone, as its trade was deleted (#180).
  const topOf = (place: number) => {
    const all = rows.current?.children;
    const row = all?.[place] ?? all?.[all.length - 1];
    return row?.getBoundingClientRect().top ?? 0;
  };
  useLayoutEffect(() => {
    // None for a trade opened again after a sign-in: the page is not moved.
    if (!left.current) return;
    if (hidden) return scrollTo(0, 0);
    const { place, top } = left.current;
    left.current = undefined;
    // Not under "Saved.", which stays at the top of the screen.
    const line = document.querySelector(".saved")?.clientHeight ?? top;
    const back = () => scrollBy(0, topOf(place) - Math.max(top, line));
    back();
    // Once more when the rows around it have been drawn.
    requestAnimationFrame(() => {
      back();
      history.scrollRestoration = "auto";
    });
  }, [hidden]);

  const word = words[language];
  const say = tradeListWords[language];
  if (list === undefined || (hidden && total === 0)) return null;
  if (list === "missing") return <p role="alert">{say.missing}</p>;
  if (list.length === 0) {
    return (
      <>
        <p>{word.homeNone}</p>
        <button type="button" class="button-primary" onClick={add}>
          {word.homeFirst}
        </button>
      </>
    );
  }
  const choose = (next: Sorting) => {
    keepSorting(next);
    setSorting(next);
    setShown(FIRST);
  };
  const tap = (place: number, index: number) => {
    left.current = { place, top: topOf(place) };
    history.scrollRestoration = "manual";
    open?.(index);
  };
  return (
    <div hidden={hidden}>
      <div class="sorting">
        {(["newest", "oldest"] as const).map((choice) => (
          <button
            key={choice}
            type="button"
            aria-pressed={choice === sorting}
            onClick={() => choose(choice)}
          >
            {say[choice]}
          </button>
        ))}
      </div>
      <ul class="trades" ref={rows}>
        {list.slice(0, shown).map((trade, i) => (
          // Rows have no ID yet (#70): the place in the list is the key.
          <Row
            key={i}
            trade={trade}
            language={language}
            {...(open && { open: () => tap(i, trade.index) })}
          />
        ))}
      </ul>
    </div>
  );
}
