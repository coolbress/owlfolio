import { expect, test } from "vitest";
import type { Clock } from "./request";
import { type Kept, openZone, openZoneAsk } from "./zone";

const never: Clock = { sleep: async () => {}, random: () => 0 };

// One sheet's time zone as Sheets answers for it, and every request it saw.
// `keeps` is what Google keeps of a name written: another value, such as
// `GMT+09:00`, stands for a fixed offset kept in its place.
function sheet(
  zone: string,
  { keeps, status }: { keeps?: string; status?: number } = {},
) {
  const log: string[] = [];
  const written: unknown[] = [];
  const types: string[] = [];
  const fetcher = async (url: string, init: RequestInit = {}) => {
    if (init.method === "POST") {
      types.push(new Headers(init.headers).get("Content-Type") ?? "");
      const body = JSON.parse(String(init.body));
      written.push(body);
      log.push("set");
      if (status) return new Response("", { status });
      zone =
        keeps ??
        body.requests[0].updateSpreadsheetProperties.properties.timeZone;
      return Response.json({});
    }
    log.push(`read ${new URL(url).searchParams.get("fields")}`);
    return Response.json({ properties: { timeZone: zone, locale: "ko_KR" } });
  };
  return { log, written, types, fetcher, zone: () => zone };
}

const api = (fake: ReturnType<typeof sheet>, token = "t") =>
  openZone("s1", () => token || undefined, fake.fetcher, never);

test("a new sheet on America/Los_Angeles is read, set to the device's name and read again", async () => {
  const fake = sheet("America/Los_Angeles");
  expect(await api(fake).set("Asia/Seoul")).toEqual({ state: "set" });
  expect(fake.log).toEqual([
    "read properties.timeZone",
    "set",
    "read properties.timeZone",
  ]);
  expect(fake.zone()).toBe("Asia/Seoul");
});

test("the request names timeZone only: no locale, no cell, sent as JSON", async () => {
  const fake = sheet("America/Los_Angeles");
  await api(fake).set("Asia/Seoul");
  expect(fake.types).toEqual(["application/json"]);
  expect(fake.written).toEqual([
    {
      requests: [
        {
          updateSpreadsheetProperties: {
            properties: { timeZone: "Asia/Seoul" },
            fields: "timeZone",
          },
        },
      ],
    },
  ]);
});

test("a zone Google kept as an offset is not set: the sheet's is named", async () => {
  const fake = sheet("America/Los_Angeles", { keeps: "GMT+09:00" });
  expect(await api(fake).set("Asia/Seoul")).toEqual({
    state: "notSet",
    sheet: "GMT+09:00",
  });
});

test("a zone already the device's is not written", async () => {
  const fake = sheet("Asia/Seoul");
  expect(await api(fake).set("Asia/Seoul")).toEqual({ state: "set" });
  expect(fake.log).toEqual(["read properties.timeZone"]);
});

test("a refused or unsigned request is said, not passed over", async () => {
  expect(
    await api(sheet("Etc/UTC", { status: 403 })).set("Asia/Seoul"),
  ).toEqual({
    state: "unreachable",
  });
  expect(await api(sheet("Etc/UTC"), "").read()).toEqual({
    state: "signedOut",
  });
  expect(
    await api(sheet("Etc/UTC", { status: 500 })).set("Asia/Seoul"),
  ).toEqual({
    state: "failed",
  });
});

// The question, with the phone's zone and what the phone kept.
function question(fake: ReturnType<typeof sheet>, device: string, kept?: Kept) {
  const keptNow: { pair?: Kept } = kept ? { pair: kept } : {};
  const draws: number[] = [];
  const ask = openZoneAsk({
    api: api(fake),
    id: "s1",
    device: () => device,
    kept: () => keptNow.pair,
    keep: (pair) => {
      keptNow.pair = pair;
    },
    changed: () => draws.push(1),
  });
  return { ask, keptNow, draws };
}

test("the sheet's zone is known once read, asked or not, and the screen is told", async () => {
  const equal = question(sheet("Asia/Seoul"), "Asia/Seoul");
  expect(equal.ask.zone()).toBeUndefined();
  await equal.ask.check();
  expect(equal.ask.zone()).toBe("Asia/Seoul");
  expect(equal.draws).toHaveLength(1);
  // A pair already kept is not asked, but the zone it reads is still known.
  const pair = { id: "s1", sheet: "America/Los_Angeles", device: "Asia/Seoul" };
  const silenced = question(sheet("America/Los_Angeles"), "Asia/Seoul", pair);
  await silenced.ask.check();
  expect(silenced.ask.view()).toBeUndefined();
  expect(silenced.ask.zone()).toBe("America/Los_Angeles");
  expect(silenced.draws).toHaveLength(1);
  // A sheet no longer this phone's is not drawn for.
  const stopped = question(sheet("Asia/Seoul"), "Asia/Seoul");
  stopped.ask.stop();
  await stopped.ask.check();
  expect(stopped.draws).toHaveLength(0);
});

test("the zone known is the sheet's after a change, and what Google kept when it did not take the name", async () => {
  const changed = question(sheet("America/Los_Angeles"), "Asia/Seoul");
  await changed.ask.check();
  expect(changed.ask.zone()).toBe("America/Los_Angeles");
  changed.ask.view()?.change();
  await flush();
  expect(changed.ask.zone()).toBe("Asia/Seoul");
  const odd = question(
    sheet("America/Los_Angeles", { keeps: "GMT+09:00" }),
    "Asia/Seoul",
  );
  await odd.ask.check();
  odd.ask.view()?.change();
  await flush();
  expect(odd.ask.zone()).toBe("GMT+09:00");
  // A read that failed (no token) tells nothing.
  const failed = openZoneAsk({
    api: api(sheet("Etc/UTC"), ""),
    id: "s1",
    device: () => "Asia/Seoul",
    kept: () => undefined,
    keep: () => {},
    changed: () => {},
  });
  await failed.check();
  expect(failed.zone()).toBeUndefined();
});

test("equal zones: nothing asked, nothing written", async () => {
  const fake = sheet("Asia/Seoul");
  const { ask } = question(fake, "Asia/Seoul");
  await ask.check();
  expect(ask.view()).toBeUndefined();
  expect(fake.log).toEqual(["read properties.timeZone"]);
});

test("different zones are asked once, naming both; change sets it", async () => {
  const fake = sheet("America/Los_Angeles");
  const { ask } = question(fake, "Asia/Seoul");
  await ask.check();
  await ask.check();
  expect(ask.view()).toMatchObject({
    sheet: "America/Los_Angeles",
    device: "Asia/Seoul",
  });
  expect(fake.log).toEqual(["read properties.timeZone"]);
  ask.view()?.change();
  await flush();
  expect(ask.view()).toBeUndefined();
  expect(fake.zone()).toBe("Asia/Seoul");
  expect(fake.log).toEqual([
    "read properties.timeZone",
    "read properties.timeZone",
    "set",
    "read properties.timeZone",
  ]);
});

test("a change Google did not keep is said on the question, which stays", async () => {
  const fake = sheet("America/Los_Angeles", { keeps: "GMT+09:00" });
  const { ask } = question(fake, "Asia/Seoul");
  await ask.check();
  ask.view()?.change();
  await flush();
  expect(ask.view()?.unset).toEqual({ sheet: "GMT+09:00" });
});

test("keep writes nothing; the same pair is not asked again, a third zone is", async () => {
  const fake = sheet("America/Los_Angeles");
  const first = question(fake, "Asia/Seoul");
  await first.ask.check();
  first.ask.view()?.keep();
  expect(first.ask.view()).toBeUndefined();
  expect(fake.log).toEqual(["read properties.timeZone"]);
  expect(first.keptNow.pair).toEqual({
    id: "s1",
    sheet: "America/Los_Angeles",
    device: "Asia/Seoul",
  });
  const again = question(fake, "Asia/Seoul", first.keptNow.pair);
  await again.ask.check();
  expect(again.ask.view()).toBeUndefined();
  const third = question(fake, "Europe/Berlin", first.keptNow.pair);
  await third.ask.check();
  expect(third.ask.view()).toMatchObject({ device: "Europe/Berlin" });
});

test("a pair kept for another sheet's ID does not silence this one", async () => {
  const fake = sheet("America/Los_Angeles");
  const { ask } = question(fake, "Asia/Seoul", {
    id: "other",
    sheet: "America/Los_Angeles",
    device: "Asia/Seoul",
  });
  await ask.check();
  expect(ask.view()).toBeDefined();
});

const flush = () => new Promise((done) => setTimeout(done, 0));
