// What Home shows (#172): each figure is one value read by name, as the sheet
// worked it out. Nothing here adds or subtracts two values.
import { formatMoney, formatNumber } from "./format";
import { HOLDING_NAMES, type Holding, readHoldings } from "./holdings";
import type { Read, Value } from "./sheets";
import { readTrades } from "./trades";
import type { Language } from "./words";

export const HOME_NAMES = [
  "owl_first_day",
  "owl_total_assets",
  "owl_net_deposits",
  "owl_track_cash",
  "owl_total_gain",
  "owl_parts",
  "owl_warning",
  "owl_signals",
  "owl_div_ytd",
  "owl_div_ttm",
  // The sheet's own rates (#509): gain over net deposits, and today's change.
  "owl_return_rate",
  "owl_today_change",
  "owl_today_change_rate",
  ...HOLDING_NAMES,
] as const;

export type Values = Extract<Read, { state: "read" }>["values"];

// A figure: `null` is a cell with no value (empty, or an error value).
export type Amount = number | null;

export type Home = {
  base: string;
  // No trades: nothing else is shown.
  empty: boolean;
  // The warning line, then each code-1 sentence, as written.
  warnings: string[];
  // A figure absent here is a name the sheet lacks: its line is left out.
  total?: Amount;
  netIn?: Amount;
  // "yes" or "no", for the caption.
  track?: "yes" | "no";
  gain?: Amount;
  // Fractions (0.235 is 23.5%). `null`: the cell is empty, as on a sheet with
  // no net deposits or no quote; a name the sheet lacks leaves the key out.
  returnRate?: Amount;
  todayChange?: Amount;
  todayRate?: Amount;
  parts: { label: string; amount: Amount }[];
  dividends?: { year: Amount; twelve: Amount };
  // The holdings now held, in the order to show them (#173).
  holdings: Holding[];
};

// The cell of a name; `undefined` when the sheet lacks the name.
function cell(values: Values, name: string) {
  const got = values[name];
  return got === undefined || got === "missing"
    ? undefined
    : (got[0]?.[0] ?? null);
}

const amount = (value: Value | undefined): Amount | undefined =>
  value === undefined ? undefined : typeof value === "number" ? value : null;

const text = (value: Value | undefined) =>
  typeof value === "string" && value.trim() !== "" ? value : undefined;

// Whether Home's names have been read: false before the first read.
export function homeRead(values: Values): boolean {
  return HOME_NAMES.every((name) => name in values);
}

// No trade row (#324, #354): rows the totals leave out still count, as
// they leave `owl_first_day` empty. The trades list comes in Home's read with
// TRADE_NAMES (session.ts); without it, that day decides. A row counts as the
// trade list counts it; its order and language do not change the count.
function noTrades(values: Values): boolean {
  const listed = readTrades(values, "newest", "en");
  return Array.isArray(listed)
    ? listed.length === 0
    : cell(values, "owl_first_day") === null;
}

export function readHome(values: Values): Home {
  const base = text(cell(values, "owl_base_currency")) ?? "";
  const signals = values.owl_signals;
  const warning = text(cell(values, "owl_warning"));
  // A sentence said twice is said once.
  const warnings = [
    ...new Set([
      ...(warning ? [warning] : []),
      // Chosen by the code, read unformatted: 1 warns. Never by the words. The
      // sixth row is the drawdown's, left out until #50 gives it a value.
      ...(Array.isArray(signals) ? signals.slice(0, 5) : []).flatMap((row) => {
        const sentence = text(row[2]);
        return row[1] === 1 && sentence ? [sentence] : [];
      }),
    ]),
  ];
  const track = cell(values, "owl_track_cash");
  const parts = values.owl_parts;
  const year = amount(cell(values, "owl_div_ytd"));
  const twelve = amount(cell(values, "owl_div_ttm"));
  const total = amount(cell(values, "owl_total_assets"));
  const netIn = amount(cell(values, "owl_net_deposits"));
  const gain = amount(cell(values, "owl_total_gain"));
  const returnRate = amount(cell(values, "owl_return_rate"));
  const todayChange = amount(cell(values, "owl_today_change"));
  const todayRate = amount(cell(values, "owl_today_change_rate"));
  return {
    base,
    empty: noTrades(values),
    warnings,
    ...(total !== undefined && { total }),
    ...(netIn !== undefined && { netIn }),
    ...((track === "yes" || track === "no") && { track }),
    ...(gain !== undefined && { gain }),
    ...(returnRate !== undefined && { returnRate }),
    ...(todayChange !== undefined && { todayChange }),
    ...(todayRate !== undefined && { todayRate }),
    parts: (Array.isArray(parts) ? parts : []).flatMap((row) => {
      const label = text(row[0]);
      return label ? [{ label, amount: amount(row[2]) ?? null }] : [];
    }),
    ...(year !== undefined &&
      twelve !== undefined && { dividends: { year, twelve } }),
    holdings: readHoldings(values),
  };
}

// Money in the base. Only KRW and USD can be started today (#3); any other
// code is a number and its code.
export function money(n: number, base: string, language: Language): string {
  return base === "KRW" || base === "USD"
    ? formatMoney(n, base, language)
    : `${formatNumber(n, language)} ${base}`;
}

// A gain or a part: a rise carries its plus, a fall its minus, and one that
// rounds to zero neither (#426).
export function signed(n: number, base: string, language: Language): string {
  const text = money(n, base, language);
  return n > 0 && text !== money(0, base, language) ? `+${text}` : text;
}
