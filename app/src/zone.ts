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
