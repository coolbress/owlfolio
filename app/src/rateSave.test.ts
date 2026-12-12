import { afterEach, expect, test, vi } from "vitest";
import type { Values } from "./homeFigures";
import { openRateSaver } from "./rateSave";
import type { Value } from "./sheets";
import type { Rated, RateRow } from "./write";

afterEach(() => {
  vi.unstubAllGlobals();
});

// 2026-12-12 20:00 UTC: Seoul is already on the 13th (46369), Los Angeles
// still on the 12th (46368).
const NOW = new Date("2026-12-12T20:00:00Z");
const SEOUL_DAY = 46369;

// A read showing USD and JPY with a live rate, and EUR with none.
const live = (extra: Values = {}): Values => ({
  owl_base_currency: [["KRW"]],
  owl_currencies: [["KRW"], ["USD"], ["EUR"], ["JPY"]],
  owl_currency_live: [[null], [1380.5], [null], [9.1]],
  owl_saved_rates: [],
  owl_saved_rate_dates: [],
  ...extra,
});

// A saver whose writer keeps each call and answers `answer`.
function saver(
  answer: Rated = { state: "rated" },
  zone: () => Promise<string | { state: "failed" }> = async () => "Asia/Seoul",
) {
  const calls: { rows: readonly RateRow[]; day: number }[] = [];
  const zones: string[] = [];
  const save = openRateSaver({
    writer: {
      rates: async (rows, day) => {
        calls.push({ rows, day });
        return answer;
      },
    },
    zone: async () => {
      const got = await zone();
      if (typeof got === "string") zones.push(got);
      return got;
    },
    now: () => NOW,
  });
  return { save, calls, zones };
}

test("the rates Google gave are written in one call: USD and JPY with the sheet's day, EUR left", async () => {
  const { save, calls } = saver();
  expect(await save(live())).toEqual({ state: "rated" });
  expect(calls).toEqual([
    {
      rows: [
        { index: 1, rate: 1380.5, code: "USD" },
        { index: 3, rate: 9.1, code: "JPY" },
      ],
      day: SEOUL_DAY,
    },
  ]);
});

test("the day is the sheet's, not the device's, when the two zones' dates differ", async () => {
  // At this moment it is still the 12th in Los Angeles and already the 13th in
  // Seoul: the day follows the zone the sheet names.
  const { save, calls } = saver(undefined, async () => "America/Los_Angeles");
  await save(live());
  expect(calls[0]?.day).toBe(46368);
  const seoul = saver(undefined, async () => "Asia/Seoul");
  await seoul.save(live());
  expect(seoul.calls[0]?.day).toBe(SEOUL_DAY);
});

test("a second refresh the same day with the same rates sends no write", async () => {
  const saved: Value[][] = [[], [1380.5, "USD"], [], [9.1, "JPY"]];
  const days: Value[][] = [[null], [SEOUL_DAY], [null], [SEOUL_DAY]];
  const { save, calls } = saver();
  const same = live({ owl_saved_rates: saved, owl_saved_rate_dates: days });
  expect(await save(same)).toEqual({ state: "none" });
  expect(calls).toEqual([]);
});

test("the switch off writes nothing, and nothing the app keeps on the phone turns it back on", async () => {
  // The phone's storage is never asked: any use of it would throw. Clearing it
  // changes nothing of what the sheet says.
  const never = () => {
    throw new Error("the phone's storage is not the switch");
  };
  const storage = { getItem: never, setItem: never, removeItem: never };
  vi.stubGlobal("localStorage", storage);
  vi.stubGlobal("sessionStorage", storage);
  const { save, calls, zones } = saver();
  const off = live({ owl_save_rates: [[false]] });
  expect(await save(off)).toEqual({ state: "none" });
  expect(await save(off)).toEqual({ state: "none" });
  expect(calls).toEqual([]);
  // Nothing to write, so the sheet's zone is not even asked.
  expect(zones).toEqual([]);
  // On, or a sheet without the switch's name: written.
  expect(await save(live({ owl_save_rates: [[true]] }))).toEqual({
    state: "rated",
  });
  expect(await save(live({ owl_save_rates: "missing" }))).toEqual({
    state: "rated",
  });
  expect(calls).toHaveLength(2);
});

test("a sheet with no live rate, or without the saved rates' name, writes nothing and asks nothing", async () => {
  const { save, calls, zones } = saver();
  const none = live({ owl_currency_live: [[null], [null], [0], ["x"]] });
  expect(await save(none)).toEqual({ state: "none" });
  expect(await save(live({ owl_saved_rates: "missing" }))).toEqual({
    state: "none",
  });
  expect(calls).toEqual([]);
  expect(zones).toEqual([]);
});

test("another contract version is left alone, a running save is waited for, trouble is a failure", async () => {
  const other = saver({ state: "other", app: 8 });
  expect(await other.save(live())).toEqual({ state: "other" });
  const busy = saver({ state: "saving" });
  expect(await busy.save(live())).toEqual({ state: "busy" });
  for (const state of ["failed", "busy", "unreachable", "signedOut"] as const) {
    const trouble = saver({ state });
    expect(await trouble.save(live())).toEqual({ state: "failed" });
  }
  const sent = saver({ state: "failed", written: true });
  expect(await sent.save(live())).toEqual({ state: "failed" });
});

test("a sheet zone that cannot be read, or that this device does not know, writes nothing: a failure when a rate is certain to need writing", async () => {
  const unread = saver(undefined, async () => ({ state: "failed" }));
  expect(await unread.save(live())).toEqual({ state: "failed" });
  const unknown = saver(undefined, async () => "Mars/Olympus_Mons");
  expect(await unknown.save(live())).toEqual({ state: "failed" });
  expect(unread.calls).toEqual([]);
  expect(unknown.calls).toEqual([]);
});

test("a zone that cannot be read is no failure when every rate and code is already saved with a day", async () => {
  const saved: Value[][] = [[], [1380.5, "USD"], [], [9.1, "JPY"]];
  const days: Value[][] = [[null], [SEOUL_DAY - 1], [null], [SEOUL_DAY - 1]];
  const held = live({ owl_saved_rates: saved, owl_saved_rate_dates: days });
  for (const zone of [
    async () => ({ state: "failed" }) as const,
    async () => "Mars/Olympus_Mons",
  ]) {
    const { save, calls } = saver(undefined, zone);
    // The day cannot be told, so the old day is left; the next read with the
    // zone writes it. Nothing was needed that could be written.
    expect(await save(held)).toEqual({ state: "none" });
    expect(calls).toEqual([]);
  }
  // A saved rate that moved still fails: it was certain to need writing.
  const moved = live({
    owl_currency_live: [[null], [1400], [null], [9.1]],
    owl_saved_rates: saved,
    owl_saved_rate_dates: days,
  });
  const { save } = saver(undefined, async () => ({ state: "failed" }));
  expect(await save(moved)).toEqual({ state: "failed" });
});
