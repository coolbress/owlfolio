// The sheet's time zone (#167): read, set to the device's by name, read again.
// The one write outside the cell rules; the request names `timeZone` only,
// never the locale, and no trade row is read or written.
import { Busy, type Clock, type Fetch, realClock, send } from "./request";

const SHEETS = "https://sheets.googleapis.com/v4/spreadsheets/";

type Trouble = "signedOut" | "busy" | "unreachable" | "failed";

export type ZoneRead = { state: "read"; zone: string } | { state: Trouble };

export type ZoneSet =
  | { state: "set" }
  // Google kept something other than the name sent, such as `GMT+09:00`.
  | { state: "notSet"; sheet: string }
  | { state: Trouble };

// A request's answer, or the trouble it ended in.
async function call(
  id: string,
  suffix: string,
  init: RequestInit,
  token: () => string | undefined,
  fetcher: Fetch,
  clock: Clock,
): Promise<Response | { state: Trouble }> {
  const held = token();
  if (!held) return { state: "signedOut" };
  let response: Response;
  try {
    response = await send(
      fetcher,
      `${SHEETS}${encodeURIComponent(id)}${suffix}`,
      {
        ...init,
        headers: {
          Authorization: `Bearer ${held}`,
          ...(init.body && { "Content-Type": "application/json" }),
        },
      },
      clock,
    );
  } catch (error) {
    return { state: error instanceof Busy ? "busy" : "failed" };
  }
  if (response.status === 401) return { state: "signedOut" };
  if (response.status === 403 || response.status === 404) {
    return { state: "unreachable" };
  }
  return response.ok ? response : { state: "failed" };
}

export function openZone(
  id: string,
  token: () => string | undefined,
  fetcher: Fetch = (url, init) => fetch(url, init),
  clock: Clock = realClock,
) {
  async function read(): Promise<ZoneRead> {
    const response = await call(
      id,
      "?fields=properties.timeZone",
      {},
      token,
      fetcher,
      clock,
    );
    if (!(response instanceof Response)) return response;
    try {
      const zone = (await response.json())?.properties?.timeZone;
      return typeof zone === "string"
        ? { state: "read", zone }
        : { state: "failed" };
    } catch {
      return { state: "failed" };
    }
  }

  // Read, set, read: the zone counts as set only when Google kept the name.
  async function set(device: string): Promise<ZoneSet> {
    const before = await read();
    if (before.state !== "read") return before;
    if (before.zone === device) return { state: "set" };
    const body = {
      requests: [
        {
          updateSpreadsheetProperties: {
            properties: { timeZone: device },
            fields: "timeZone",
          },
        },
      ],
    };
    const wrote = await call(
      id,
      ":batchUpdate",
      { method: "POST", body: JSON.stringify(body) },
      token,
      fetcher,
      clock,
    );
    if (!(wrote instanceof Response)) return wrote;
    const after = await read();
    if (after.state !== "read") return after;
    return after.zone === device
      ? { state: "set" }
      : { state: "notSet", sheet: after.zone };
  }

  return { read, set };
}

// What the person is asked once the sheet's zone differs from the device's.
export type ZoneAsk = {
  sheet: string;
  device: string;
  // A change under way.
  working?: true;
  // The last change did not end well: the zone the sheet reads, when known.
  unset?: { sheet?: string };
  change: () => void;
  keep: () => void;
};

// The pair the person kept, bound to the sheet it was said of.
export type Kept = { id: string; sheet: string; device: string };

// Asks once per opening, after a good read of the sheet's version gate, and
// never when the pair was kept. The zone is never changed without a yes.
export function openZoneAsk({
  api,
  id,
  device,
  kept,
  keep,
  changed,
}: {
  api: ReturnType<typeof openZone>;
  id: string;
  device: () => string;
  kept: () => Kept | undefined;
  keep: (pair: Kept) => void;
  changed: () => void;
}) {
  let started = false;
  let stopped = false;
  let asked: Omit<ZoneAsk, "change" | "keep"> | undefined;
  // The zone the sheet reads, as last read or set; none before the first read.
  let sheetZone: string | undefined;

  const set = (next: typeof asked) => {
    asked = next;
    if (!stopped) changed();
  };

  async function check() {
    if (started) return;
    started = true;
    const now = device();
    const read = await api.read();
    if (read.state !== "read") return;
    sheetZone = read.zone;
    const k = kept();
    if (
      read.zone === now ||
      (k?.id === id && k.sheet === read.zone && k.device === now)
    ) {
      // Nothing to ask, but the screen is told the zone.
      if (!stopped) changed();
      return;
    }
    set({ sheet: read.zone, device: now });
  }

  async function change() {
    if (!asked || asked.working) return;
    const { sheet, device: now } = asked;
    set({ sheet, device: now, working: true });
    const done = await api.set(now);
    if (done.state === "set") {
      sheetZone = now;
      return set(undefined);
    }
    if (done.state === "notSet") sheetZone = done.sheet;
    set({
      sheet,
      device: now,
      unset: done.state === "notSet" ? { sheet: done.sheet } : {},
    });
  }

  function keepIt() {
    if (!asked || asked.working) return;
    keep({ id, sheet: asked.sheet, device: asked.device });
    set(undefined);
  }

  return {
    check,
    // The sheet is no longer this phone's: nothing more is drawn.
    stop: () => {
      stopped = true;
    },
    view: (): ZoneAsk | undefined =>
      asked && { ...asked, change, keep: keepIt },
    zone: () => sheetZone,
  };
}
