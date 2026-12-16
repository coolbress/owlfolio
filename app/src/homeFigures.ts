// What Home shows (#172): each figure is one value read by name, as the sheet
// worked it out. Nothing here adds or subtracts two values.
import { formatMoney, formatNumber, formatPercent } from "./format";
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
  // The section rows (#502).
  "owl_twr",
  "owl_benchmark_name",
  "owl_class_shares",
  "owl_signal_short",
  // The gains row's tiny picture (#503).
  "owl_months",
  ...HOLDING_NAMES,
] as const;

// Read with Home's, for the gains screen alone (#505): Home draws without them.
export const GAINS_NAMES = ["owl_xirr", "owl_parts_share"] as const;

export type Values = Extract<Read, { state: "read" }>["values"];

// A figure: `null` is a cell with no value (empty, or an error value).
export type Amount = number | null;

// What the four section rows say. A key is absent where the sheet lacks the name.
export type SectionFigures = {
  twr?: Amount;
  benchmark?: string;
  // How many holdings are held now, and the largest class with its share.
  held?: number;
  topClass?: { name: string; share: number };
  twelve?: Amount;
  // How many signals warn (code 1), and the sheet's short line of the first.
  warns?: number;
  warnLine?: string;
  // The tiny pictures (#503): every class (and cash) with a share, and each
  // month's income, oldest first. Absent with nothing to draw. A share below 0
  // (cash overdrawn) is listed on the holdings screen and drawn nowhere (#505).
  classes?: { name: string; share: number }[];
  months?: { month: string; income: Amount }[];
};

function classShares(values: Values): SectionFigures["classes"] {
  // Over a total of 0 or less the sheet's shares turn their signs: no picture.
  const total = amount(cell(values, "owl_total_assets"));
  if (typeof total === "number" && total <= 0) return;
  const got = values.owl_class_shares;
  const rows = (Array.isArray(got) ? got : []).flatMap((row) => {
    const name = text(row[0]);
    const share = row[1];
    return name && typeof share === "number" && share !== 0
      ? [{ name, share }]
      : [];
  });
  return rows.some((row) => row.share > 0) ? rows : undefined;
}

function readMonths(values: Values): SectionFigures["months"] {
  const got = values.owl_months;
  if (!Array.isArray(got)) return;
  return got.map((row) => ({
    month: text(row[0]) ?? "",
    // An error in the sheet is no value, not 0.
    income: typeof row[3] === "number" ? row[3] : null,
  }));
}

// Home's tiny picture is left out with nothing to draw.
function monthIncome(values: Values): SectionFigures["months"] {
  const months = readMonths(values);
  return months?.some((m) => (m.income ?? 0) > 0) ? months : undefined;
}

export type Home = {
  rows: SectionFigures;
  base: string;
  // No trades: nothing else is shown.
  empty: boolean;
  // The warning line, then each code-1 sentence, as written.
  warnings: string[];
  // The one of them that is the sheet's warning line, about its data.
  dataWarning?: string;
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
  // `share` is the sheet's, of the total gain; absent where it gives none.
  parts: { label: string; amount: Amount; share?: number }[];
  xirr?: Amount;
  // The watch list's lines, in the order shown (#505).
  signals?: Signal[];
  // Every month the sheet lists, for the gains screen's columns (#505).
  months?: SectionFigures["months"];
  dividends?: { year: Amount; twelve: Amount };
  // The holdings now held, in the order to show them (#173).
  holdings: Holding[];
  // Today's map (#503): the holdings, and cash's share where the sheet lists
  // it. Absent where the sheet lacks a name the map needs.
  map?: { holdings: Holding[]; cash?: number };
};

// Cash is a row of `owl_class_shares` under the sheet's word for it, in the
// build's language; a sheet with no cash has no such row.
function todayMap(values: Values, holdings: Holding[]): Home["map"] {
  const classes = values.owl_class_shares;
  if (!Array.isArray(values.owl_holdings) || !Array.isArray(classes)) return;
  const cash = classes.find((row) => row[0] === "현금" || row[0] === "Cash");
  return {
    holdings,
    ...(typeof cash?.[1] === "number" && { cash: cash[1] }),
  };
}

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

// The sheet's fraction as a signed percentage with its colour; `undefined` for
// an empty cell or a name the sheet lacks. No colour where it rounds to zero.
export function ratio(n: Amount | undefined, language: Language) {
  if (n === undefined || n === null) return undefined;
  const text = formatPercent(n, language, true);
  return {
    text,
    tone: /^[+\-−]/.test(text) ? (n > 0 ? "up" : "down") : undefined,
  };
}

// One line of the watch list (#505). `at` is the sheet's row, and the code is
// 1 warn, 2 note or 3 good: a signal is told by it, never by its words.
export type Signal = {
  at: number;
  code?: 1 | 2 | 3;
  label?: string;
  sentence?: string;
};

// The one list Home's count and warnings and the watch screen all read: warn,
// note, good, then lines without a code, each in the sheet's order. A row that
// says nothing is no line.
function readSignals(values: Values): Signal[] | undefined {
  const got = values.owl_signals;
  if (!Array.isArray(got)) return;
  return got
    .flatMap((row, at): Signal[] => {
      const [label, code, sentence] = [text(row[0]), row[1], text(row[2])];
      if (!label && !sentence) return [];
      return [
        {
          at,
          ...((code === 1 || code === 2 || code === 3) && { code }),
          ...(label && { label }),
          ...(sentence && { sentence }),
        },
      ];
    })
    .sort((a, b) => (a.code ?? 4) - (b.code ?? 4));
}

const warning1 = (signals: Signal[] | undefined) =>
  (signals ?? []).filter((signal) => signal.code === 1);

function sections(
  values: Values,
  signals: Signal[] | undefined,
): SectionFigures {
  const [shares, income] = [classShares(values), monthIncome(values)];
  const twr = amount(cell(values, "owl_twr"));
  const benchmark = text(cell(values, "owl_benchmark_name"));
  const twelve = amount(cell(values, "owl_div_ttm"));
  const classes = values.owl_class_shares;
  const [name, share] = (Array.isArray(classes) ? classes[0] : undefined) ?? [];
  const warned = warning1(signals);
  const short = values.owl_signal_short;
  const line =
    Array.isArray(short) && warned[0]
      ? text(short[warned[0].at]?.[0])
      : undefined;
  return {
    ...(twr !== undefined && { twr }),
    ...(benchmark !== undefined && { benchmark }),
    ...(Array.isArray(values.owl_holdings) && {
      held: readHoldings(values).length,
    }),
    ...(text(name) !== undefined &&
      typeof share === "number" && {
        topClass: { name: String(name), share },
      }),
    ...(twelve !== undefined && { twelve }),
    ...(shares && { classes: shares }),
    ...(income && { months: income }),
    ...(signals && { warns: warned.length }),
    ...(line !== undefined && { warnLine: line }),
  };
}

export function readHome(values: Values): Home {
  const base = text(cell(values, "owl_base_currency")) ?? "";
  const signals = readSignals(values);
  const warning = text(cell(values, "owl_warning"));
  // A sentence said twice is said once.
  const warnings = [
    ...new Set([
      ...(warning ? [warning] : []),
      ...warning1(signals).flatMap(({ sentence }) =>
        sentence ? [sentence] : [],
      ),
    ]),
  ];
  const track = cell(values, "owl_track_cash");
  const parts = values.owl_parts;
  const shares = values.owl_parts_share;
  const xirr = amount(cell(values, "owl_xirr"));
  const year = amount(cell(values, "owl_div_ytd"));
  const twelve = amount(cell(values, "owl_div_ttm"));
  const total = amount(cell(values, "owl_total_assets"));
  const netIn = amount(cell(values, "owl_net_deposits"));
  const gain = amount(cell(values, "owl_total_gain"));
  const returnRate = amount(cell(values, "owl_return_rate"));
  const todayChange = amount(cell(values, "owl_today_change"));
  const todayRate = amount(cell(values, "owl_today_change_rate"));
  const holdings = readHoldings(values);
  const map = todayMap(values, holdings);
  const months = readMonths(values);
  return {
    ...(map && { map }),
    ...(months && { months }),
    ...(signals && { signals }),
    rows: sections(values, signals),
    base,
    empty: noTrades(values),
    warnings,
    ...(warning !== undefined && { dataWarning: warning }),
    ...(total !== undefined && { total }),
    ...(netIn !== undefined && { netIn }),
    ...((track === "yes" || track === "no") && { track }),
    ...(gain !== undefined && { gain }),
    ...(returnRate !== undefined && { returnRate }),
    ...(todayChange !== undefined && { todayChange }),
    ...(todayRate !== undefined && { todayRate }),
    parts: (Array.isArray(parts) ? parts : []).flatMap((row, i) => {
      const label = text(row[0]);
      const share = Array.isArray(shares) ? shares[i]?.[0] : undefined;
      return label
        ? [
            {
              label,
              amount: amount(row[2]) ?? null,
              ...(typeof share === "number" && { share }),
            },
          ]
        : [];
    }),
    ...(xirr !== undefined && { xirr }),
    ...(year !== undefined &&
      twelve !== undefined && { dividends: { year, twelve } }),
    holdings,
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
