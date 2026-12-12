// A typed price taken on Home (#174), with no screen: the text typed is read
// as a number, the code's settings row is found as the last read showed it,
// and write.ts' `price` writes it with the sheet's today beside it.
import type { Values } from "./homeFigures";
import type { Value } from "./sheets";
import { readNumber, todayIn } from "./trade";
import { codeRow, type openWriter, type PriceShown } from "./write";

type Trouble = "signedOut" | "busy" | "unreachable" | "failed";

// What a press of Save came to, for the line under the field.
export type PriceDone =
  | { state: "saved" | "cleared" | "full" | "saving" | "unsure" | "other" }
  | { state: Trouble }
  // The row changed on the sheet: `price` is the code's typed price now.
  | { state: "changed"; price: Value }
  // A formula is in these cells (`E5`): nothing written.
  | { state: "formula"; cells: string[] }
  // The sheet's time zone is not one this device knows: nothing written.
  | { state: "badZone"; zone: string };

// Whether this device can tell the day in a time zone of this name.
export function knownZone(zone: string): boolean {
  try {
    new Intl.DateTimeFormat("en", { timeZone: zone });
    return true;
  } catch (error) {
    if (error instanceof RangeError) return false;
    throw error;
  }
}

// The text typed, as a price: `null` clears it. Read as the add-a-trade form
// reads a number, so `71000,5` is 71000.5 where a comma is the decimal mark.
export function readPrice(
  text: string,
): number | null | "notNumber" | "notAbove0" {
  if (text.trim() === "") return null;
  const number = readNumber(text, true);
  if (number === undefined) return "notNumber";
  return number > 0 ? number : "notAbove0";
}

// What the last read showed of the code's settings row and its day.
export function shownPrice(values: Values, code: string): PriceShown {
  const table = values.owl_ticker_settings;
  const rows = Array.isArray(table) ? table : [];
  const at = codeRow(rows, code);
  if (at < 0) return {};
  const dates = values.owl_manual_price_dates;
  const day = Array.isArray(dates) ? dates[at]?.[0] : undefined;
  return { row: rows[at] ?? [], ...(day !== undefined && { day }) };
}

export type PriceWriter = Pick<ReturnType<typeof openWriter>, "price">;

// Saves a code's typed price, `null` to clear it, and reads the sheet again:
// what the session gives Home.
export type PriceSave = (
  code: string,
  price: number | null,
) => Promise<PriceDone>;

// Writes the price, or says why not. `zone` is the sheet's time zone, read
// when not yet known: its today is the price's day, not the phone's.
export async function savePrice({
  writer,
  values,
  code,
  price,
  zone,
  now,
}: {
  writer: PriceWriter;
  values: Values;
  code: string;
  price: number | null;
  zone: () => Promise<string | { state: Trouble }>;
  now: Date;
}): Promise<PriceDone> {
  const sheetZone = await zone();
  if (typeof sheetZone !== "string") return sheetZone;
  // A zone this device does not know would give `todayIn` the phone's own
  // day, written as the sheet's with no word of it: nothing is written.
  // Decided 2026-12-11.
  if (!knownZone(sheetZone)) return { state: "badZone", zone: sheetZone };
  const day = todayIn(sheetZone, now);
  const done = await writer.price(code, shownPrice(values, code), price, day);
  switch (done.state) {
    case "priced":
      if (done.differs.length > 0) return { state: "unsure" };
      return { state: price === null ? "cleared" : "saved" };
    case "changed":
      return { state: "changed", price: done.price };
    case "formula":
      return { state: "formula", cells: done.cells };
    case "full":
    case "saving":
    case "other":
      return { state: done.state };
    default:
      // Sent, then trouble: it may have landed unseen.
      return "written" in done ? { state: "unsure" } : { state: done.state };
  }
}
