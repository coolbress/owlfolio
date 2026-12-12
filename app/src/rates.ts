// The rates Google gave, to be kept in the sheet (#175): which rows of the
// currency table are written, from what a read showed. Nothing is worked out
// here but that choice; the write is write.ts'.
import type { Values } from "./homeFigures";
import { ratesOn } from "./rateSwitch";
import type { Value } from "./sheets";
import type { RateRow } from "./write";

// What a read asks for: the currency rows, Google's rate beside them, what the
// sheet holds of the saved rates and their days, and the switch (#182).
export const RATE_NAMES = [
  "owl_currencies",
  "owl_currency_live",
  "owl_saved_rates",
  "owl_saved_rate_dates",
  "owl_save_rates",
] as const;

const rowsOf = (values: Values, name: string) => {
  const got = values[name];
  return Array.isArray(got) ? got : undefined;
};

const text = (cell: Value | undefined) =>
  typeof cell === "string" && cell.trim() !== "" ? cell.trim() : undefined;

// The rows whose rate Google gave (a number above 0) and the sheet does not
// already hold as it is, with `day` where the sheet has a name for the day:
// the base's own row, and one with an empty, zero or error rate, are left, so
// the last good rate stays. Nothing when the switch reads false; a sheet with
// no switch counts as on (#3). A sheet without the date's name is judged by
// rate and code alone. With no `day` (the sheet's zone not known), a row is
// only one that is certain to need writing: its rate or code differs, or it has
// no day above 0 saved; what day it holds is not judged. `NaN` is a day no row
// holds: with it, every row with a live rate comes back, as a first look at
// whether anything could need writing at all.
export function ratesToSave(
  values: Values,
  day: number | undefined,
): RateRow[] {
  const codes = rowsOf(values, "owl_currencies");
  const live = rowsOf(values, "owl_currency_live");
  const saved = rowsOf(values, "owl_saved_rates");
  if (!codes || !live || !saved) return [];
  if (!ratesOn(values)) return [];
  const days = rowsOf(values, "owl_saved_rate_dates");
  const base = rowsOf(values, "owl_base_currency")?.[0]?.[0];
  const rows: RateRow[] = [];
  codes.forEach((row, index) => {
    const code = text(row[0]);
    const rate = live[index]?.[0];
    if (index === 0 || code === undefined || code === base) return;
    if (typeof rate !== "number" || !Number.isFinite(rate) || rate <= 0) return;
    const [kept, keptCode] = saved[index] ?? [];
    const keptDay = days?.[index]?.[0];
    const sameDay =
      days === undefined ||
      (day === undefined
        ? typeof keptDay === "number" && keptDay > 0
        : keptDay === day);
    const same = kept === rate && keptCode === code && sameDay;
    if (!same) rows.push({ index, rate, code });
  });
  return rows;
}
