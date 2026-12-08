import { expect, test } from "vitest";
import contract from "../contract.json" with { type: "json" };
import { checkSheet } from "./check";
import type { Clock } from "./request";

const TOKEN = "ya29.drive-file";
const never: Clock = { sleep: async () => {}, random: () => 0 };

type Asked = { method: string; url: string; auth: string | null };

// One converted sheet as Sheets answers for it: the three contract names in
// its first column, and its locale. It records every request; `locale` absent
// leaves it out of the answer, and `lost` drops the locale's answer.
function sheet(
  gate: unknown[],
  { locale, lost }: { locale?: string; lost?: boolean } = { locale: "ko_KR" },
) {
  const asked: Asked[] = [];
  const fetcher = async (url: string, init: RequestInit = {}) => {
    asked.push({
      method: init.method ?? "GET",
      url,
      auth: new Headers(init.headers).get("Authorization"),
    });
    const fields = new URL(url).searchParams.get("fields") ?? "";
    if (url.includes(":batchGetByDataFilter")) {
      const { dataFilters } = JSON.parse(String(init.body));
      return Response.json({
        valueRanges: dataFilters.map(
          (filter: { gridRange: { startRowIndex?: number } }) => {
            const cell = gate[filter.gridRange.startRowIndex ?? 0];
            return {
              dataFilters: [filter],
              valueRange: cell === undefined ? {} : { values: [[cell]] },
            };
          },
        ),
      });
    }
    if (fields === "properties.locale") {
      if (lost) throw new TypeError("Failed to fetch");
      return Response.json(locale ? { properties: { locale } } : {});
    }
    const names = ["owl_contract_version", "owl_language", "owl_base_currency"];
    return Response.json({
      namedRanges: names.map((name, row) => ({
        name,
        range: {
          ...(row > 0 && { startRowIndex: row }),
          endRowIndex: row + 1,
          endColumnIndex: 1,
        },
      })),
      sheets: [{ properties: { gridProperties: { rowCount: 1000 } } }],
    });
  };
  return { asked, fetcher };
}

const check = (
  fake: ReturnType<typeof sheet>,
  choice: { language: "ko" | "en"; base: "KRW" | "USD" } = {
    language: "ko",
    base: "KRW",
  },
  token: () => string | undefined = () => TOKEN,
) => checkSheet("s1", choice, token, fake.fetcher, never);

test("a sheet of the chosen language and base, of this version, is made, with its locale", async () => {
  const fake = sheet([contract.version, "ko", "KRW"]);
  expect(await check(fake)).toEqual({
    state: "made",
    id: "s1",
    locale: "ko_KR",
  });
  // Read, never written: the names, one batch of values, the locale.
  expect(
    fake.asked.map((a) => `${a.method} ${new URL(a.url).pathname}`),
  ).toEqual([
    "GET /v4/spreadsheets/s1",
    "POST /v4/spreadsheets/s1/values:batchGetByDataFilter",
    "GET /v4/spreadsheets/s1",
  ]);
  expect(fake.asked.at(-1)?.url).toMatch(/\?fields=properties.locale$/);
  expect(fake.asked.every((a) => a.auth === `Bearer ${TOKEN}`)).toBe(true);
});

test("the English template's locale is kept as it came", async () => {
  const fake = sheet([contract.version, "en", "USD"], { locale: "en_US" });
  expect(await check(fake, { language: "en", base: "USD" })).toMatchObject({
    state: "made",
    locale: "en_US",
  });
});

test.each([
  ["no locale in the answer", { locale: "" }],
  ["the locale's answer lost", { locale: "ko_KR", lost: true }],
])("with %s the sheet is still made, without a locale", async (_, how) => {
  const fake = sheet([contract.version, "ko", "KRW"], how);
  expect(await check(fake)).toEqual({ state: "made", id: "s1" });
});

test.each([
  [
    "base",
    [contract.version, "ko", "USD"],
    [{ name: "owl_base_currency", sheet: "USD", app: "KRW" }],
  ],
  [
    "language",
    [contract.version, "en", "KRW"],
    [{ name: "owl_language", sheet: "en", app: "ko" }],
  ],
  [
    "language and base",
    [contract.version, "en", "USD"],
    [
      { name: "owl_language", sheet: "en", app: "ko" },
      { name: "owl_base_currency", sheet: "USD", app: "KRW" },
    ],
  ],
  [
    "version",
    [contract.version - 1, "en", "USD"],
    [
      {
        name: "owl_contract_version",
        sheet: contract.version - 1,
        app: contract.version,
      },
    ],
  ],
  [
    "base, as an empty cell",
    [contract.version, "ko"],
    [{ name: "owl_base_currency", sheet: null, app: "KRW" }],
  ],
])(
  "a sheet of another %s stops, naming it, and nothing more is asked",
  async (_, gate, differ) => {
    const fake = sheet(gate);
    expect(await check(fake)).toEqual({ state: "mismatch", id: "s1", differ });
    expect(
      fake.asked.every(
        (a) => a.method === "GET" || a.url.includes(":batchGetByDataFilter"),
      ),
    ).toBe(true);
    expect(fake.asked.some((a) => a.url.includes("properties.locale"))).toBe(
      false,
    );
  },
);

test("with no token nothing is asked", async () => {
  const fake = sheet([contract.version, "ko", "KRW"]);
  expect(await check(fake, undefined, () => undefined)).toEqual({
    state: "signedOut",
  });
  expect(fake.asked).toEqual([]);
});

test.each([
  [401, { state: "signedOut" }],
  [403, { state: "unreachable" }],
  [404, { state: "unreachable" }],
  [500, { state: "failed" }],
])("a %i on the read-back is %o", async (status, state) => {
  const fetcher = async () => new Response("{}", { status });
  expect(
    await checkSheet(
      "s1",
      { language: "ko", base: "KRW" },
      () => TOKEN,
      fetcher,
      never,
    ),
  ).toEqual(state);
});
