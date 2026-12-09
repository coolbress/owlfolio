import { expect, test } from "vitest";
import type { Clock } from "./request";
import { openZone } from "./zone";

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
