// What Home shows (#172): each figure is one value read by name, as the sheet
// worked it out. Nothing here adds or subtracts two values.
import { formatMoney, formatNumber } from "./format";
import type { Value } from "./sheets";
import type { Language } from "./words";

export const HOME_NAMES = [
  "owl_first_day",
  "owl_total_assets",
  "owl_net_deposits",
  "owl_track_cash",
  "owl_total_gain",
  "owl_div_ytd",
  "owl_div_ttm",
] as const;

type Values = Record<string, Value[][] | "missing">;

// A figure: `null` is a cell with no value (empty, or an error value).
export type Amount = number | null;

export type Home = {
  base: string;
  // No trades: nothing else is shown.
  empty: boolean;
  // A figure absent here is a name the sheet lacks: its line is left out.
  total?: Amount;
  netIn?: Amount;
  // "yes" or "no", for the caption.
  track?: "yes" | "no";
  gain?: Amount;
  dividends?: { year: Amount; twelve: Amount };
};

// The cell of a name; `undefined` when the sheet lacks the name.
function cell(values: Values, name: string, row = 0, col = 0) {
  const got = values[name];
  if (got === undefined || got === "missing") return undefined;
  return got[row]?.[col] ?? null;
}

const amount = (value: Value | undefined): Amount | undefined =>
  value === undefined ? undefined : typeof value === "number" ? value : null;

const text = (value: Value | undefined) =>
  typeof value === "string" && value.trim() !== "" ? value : undefined;

// Nothing is read for Home yet (the last read was for another screen).
export function homeRead(values: Values): boolean {
  return HOME_NAMES.every((name) => name in values);
}

export function readHome(values: Values): Home {
  const base = text(cell(values, "owl_base_currency")) ?? "";
  const track = cell(values, "owl_track_cash");
  const year = amount(cell(values, "owl_div_ytd"));
  const twelve = amount(cell(values, "owl_div_ttm"));
  const total = amount(cell(values, "owl_total_assets"));
  const netIn = amount(cell(values, "owl_net_deposits"));
  const gain = amount(cell(values, "owl_total_gain"));
  return {
    base,
    empty: cell(values, "owl_first_day") === null,
    ...(total !== undefined && { total }),
    ...(netIn !== undefined && { netIn }),
    ...((track === "yes" || track === "no") && { track }),
    ...(gain !== undefined && { gain }),
    ...(year !== undefined &&
      twelve !== undefined && { dividends: { year, twelve } }),
  };
}

// Money in the base. Only KRW and USD can be started today (#3); any other
// code is a number and its code.
export function money(n: number, base: string, language: Language): string {
  return base === "KRW" || base === "USD"
    ? formatMoney(n, base, language)
    : `${formatNumber(n, language)} ${base}`;
}

// A gain or a part: a rise carries its plus, a fall its minus.
export function signed(n: number, base: string, language: Language): string {
  return `${n > 0 ? "+" : ""}${money(n, base, language)}`;
}
