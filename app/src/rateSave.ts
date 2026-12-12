// Keeping the rates Google gave (#175), with no screen: from a read's values,
// the rows to write (rates.ts), the sheet's today as their day, and write.ts'
// `rates`. The switch is the sheet's (`owl_save_rates`, #182): nothing here is
// kept on the phone, so clearing the app's storage changes nothing.
import type { Values } from "./homeFigures";
import { ratesToSave } from "./rates";
import { todayIn } from "./trade";
import { knownZone } from "./typedPrice";
import type { openWriter } from "./write";

// What a read's rates came to: `none` when there was nothing to write, `busy`
// when a save held the writer (the next read tries again), `other` for a
// sheet of another version, and `failed` for trouble or a day it cannot tell,
// with nothing known written.
export type RateDone = {
  state: "none" | "rated" | "busy" | "other" | "failed";
};

export type RateWriter = Pick<ReturnType<typeof openWriter>, "rates">;

export function openRateSaver({
  writer,
  zone,
  now,
}: {
  writer: RateWriter;
  // The sheet's time zone, read when not yet known.
  zone: () => Promise<string | { state: string }>;
  now: () => Date;
}) {
  return async function save(values: Values): Promise<RateDone> {
    // With no row to write whatever the day, the zone is not asked.
    if (ratesToSave(values, Number.NaN).length === 0) return { state: "none" };
    const sheetZone = await zone();
    // A zone this device does not know would give `todayIn` the phone's own
    // day, written as the sheet's with no word of it (decided 2026-12-11).
    // Without the day, only what is certain to need writing counts: with
    // every rate and code saved with a day, nothing was missed that could be
    // written, and the next read with the zone writes the day.
    if (typeof sheetZone !== "string" || !knownZone(sheetZone)) {
      const certain = ratesToSave(values, undefined);
      return { state: certain.length === 0 ? "none" : "failed" };
    }
    const day = todayIn(sheetZone, now());
    const rows = ratesToSave(values, day);
    if (rows.length === 0) return { state: "none" };
    const done = await writer.rates(rows, day);
    switch (done.state) {
      case "rated":
        return { state: "rated" };
      case "saving":
        return { state: "busy" };
      case "other":
        return { state: "other" };
      default:
        return { state: "failed" };
    }
  };
}
