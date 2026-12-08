// Checks a sheet the app has just made or found (#166): its three contract
// cells against the app's version and the choice, then its locale, which is
// read and left as the template set it. Nothing is written.
import contract from "../contract.json" with { type: "json" };
import type { Base } from "./format";
import { type Clock, type Fetch, realClock, send } from "./request";
import { GATE, openSheet, type Value } from "./sheets";
import type { Language } from "./words";

const SHEETS = "https://sheets.googleapis.com/v4/spreadsheets/";

export type Checked =
  // The sheet to remember, and its locale as read (absent if Google gave none).
  | { state: "made"; id: string; locale?: string }
  // Each cell that differs, with what the sheet holds and what the app
  // expected. After it nothing more is asked of the sheet; the file is kept.
  | {
      state: "mismatch";
      id: string;
      differ: { name: (typeof GATE)[number]; sheet: Value; app: Value }[];
    }
  // No token, or a 401.
  | { state: "signedOut" }
  // Five 429s in a row.
  | { state: "busy" }
  | { state: "failed" };

export async function checkSheet(
  id: string,
  choice: { language: Language; base: Base },
  token: () => string | undefined,
  fetcher: Fetch = (url, init) => fetch(url, init),
  clock: Clock = realClock,
): Promise<Checked> {
  const read = await openSheet(id, token, fetcher, clock).read([]);
  if (read.state === "signedOut" || read.state === "busy") {
    return { state: read.state };
  }
  if (read.state === "unreachable" || read.state === "failed") {
    return { state: "failed" };
  }
  if (read.state === "other") {
    // The other cells of another version mean nothing to this app.
    const differ = [
      { name: GATE[0], sheet: read.sheet ?? null, app: contract.version },
    ];
    return { state: "mismatch", id, differ };
  }
  const app: Value[] = [contract.version, choice.language, choice.base];
  const differ = GATE.flatMap((name, i) => {
    const cells = read.values[name];
    const sheet = cells === "missing" ? null : (cells?.[0]?.[0] ?? null);
    const wanted = app[i] ?? null;
    return sheet === wanted ? [] : [{ name, sheet, app: wanted }];
  });
  if (differ.length > 0) return { state: "mismatch", id, differ };
  return { state: "made", id, ...(await locale(id, token, fetcher, clock)) };
}

// The sheet's locale, or nothing when it cannot be read: the sheet is made and
// good either way, and the locale is never changed.
async function locale(
  id: string,
  token: () => string | undefined,
  fetcher: Fetch,
  clock: Clock,
): Promise<{ locale?: string }> {
  const held = token();
  if (!held) return {};
  try {
    const response = await send(
      fetcher,
      `${SHEETS}${encodeURIComponent(id)}?fields=properties.locale`,
      { headers: { Authorization: `Bearer ${held}` } },
      clock,
    );
    if (!response.ok) return {};
    const answer = await response.json();
    const read = answer?.properties?.locale;
    return typeof read === "string" ? { locale: read } : {};
  } catch {
    // No network, or Google still busy (`Busy`): no locale.
    return {};
  }
}
