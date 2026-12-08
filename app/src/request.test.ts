import { readdirSync, readFileSync } from "node:fs";
import { expect, test } from "vitest";
import { Busy, type Clock, send } from "./request";

// Answers with these statuses in turn, then 200; records each request.
function google(statuses: number[]) {
  const asked: [string, RequestInit][] = [];
  const fetcher = async (url: string, init: RequestInit) => {
    asked.push([url, init]);
    return new Response("{}", { status: statuses.shift() ?? 200 });
  };
  return { asked, fetcher };
}

// A fake clock: records each wait and returns at once.
function clock(random = 0.5) {
  const waits: number[] = [];
  const fake: Clock = {
    sleep: async (ms) => {
      waits.push(ms);
    },
    random: () => random,
  };
  return { waits, fake };
}

test("an answer that is not a 429 is returned at once", async () => {
  const { asked, fetcher } = google([401]);
  const { waits, fake } = clock();
  expect((await send(fetcher, "u", {}, fake)).status).toBe(401);
  expect(asked).toHaveLength(1);
  expect(waits).toEqual([]);
});

test("after a 429, waits of 2^n s plus up to 1 s, then the answer", async () => {
  const { asked, fetcher } = google([429, 429]);
  const { waits, fake } = clock();
  const init = { method: "POST", body: "{}" };
  expect((await send(fetcher, "u", init, fake)).status).toBe(200);
  // The same request each time.
  expect(asked).toEqual([
    ["u", init],
    ["u", init],
    ["u", init],
  ]);
  expect(waits).toEqual([1500, 2500]);
});

test("a good fifth answer is the answer", async () => {
  const { fetcher } = google([429, 429, 429, 429]);
  const { waits, fake } = clock();
  expect((await send(fetcher, "u", {}, fake)).status).toBe(200);
  expect(waits).toHaveLength(4);
});

test("five 429s in a row: busy, after four waits", async () => {
  const { asked, fetcher } = google([429, 429, 429, 429, 429]);
  const { waits, fake } = clock();
  await expect(send(fetcher, "u", {}, fake)).rejects.toBeInstanceOf(Busy);
  expect(asked).toHaveLength(5);
  expect(waits).toEqual([1500, 2500, 4500, 8500]);
});

test("the jitter stays from 0 up to 1 s", async () => {
  for (const [random, wait] of [
    [0, 1000],
    [0.999, 1999],
  ] as const) {
    const { fetcher } = google([429]);
    const { waits, fake } = clock(random);
    await send(fetcher, "u", {}, fake);
    expect(waits).toEqual([wait]);
  }
});

test("no other 429 handling in the app", () => {
  // The app's own code: a test may stand in for Google's 429.
  const files = readdirSync("src", { recursive: true, withFileTypes: true });
  const others = files.filter(
    (f) =>
      f.isFile() && f.name !== "request.ts" && !/\.test\.tsx?$/.test(f.name),
  );
  expect(others.length).toBeGreaterThan(5);
  for (const file of others) {
    const source = readFileSync(`${file.parentPath}/${file.name}`, "utf8");
    expect(source, file.name).not.toMatch(/\b429\b/);
  }
});
