import { afterEach, expect, test, vi } from "vitest";
import { MERGE_MS, openRefresh } from "./refresh";

afterEach(() => vi.useRealTimers());

// A refresh that ends when `end` is called; `now` is a fake clock.
function reader() {
  let time = 0;
  let ended = 0;
  const ends: (() => void)[] = [];
  const refresh = openRefresh(
    () => new Promise<void>((done) => ends.push(done)),
    () => time,
  );
  return {
    refresh,
    started: () => ends.length,
    later: (ms: number) => {
      time += ms;
    },
    // Ends the refresh under way, and lets what follows it start.
    end: async () => {
      ends[ended++]?.();
      await settle();
    },
  };
}

const settle = () => new Promise((done) => setTimeout(done, 0));

test("an open and a return within the merge start one refresh", async () => {
  const r = reader();
  r.refresh.signal("open");
  await r.end();
  r.later(MERGE_MS - 1);
  r.refresh.signal("return");
  r.refresh.signal("pull");
  expect(r.started()).toBe(1);
});

test("a return after the merge starts another", async () => {
  const r = reader();
  r.refresh.signal("open");
  await r.end();
  r.later(MERGE_MS);
  r.refresh.signal("return");
  expect(r.started()).toBe(2);
});

test("a signal while a refresh is under way starts none", () => {
  const r = reader();
  r.refresh.signal("open");
  r.later(MERGE_MS * 10);
  r.refresh.signal("pull");
  expect(r.started()).toBe(1);
});

test("a save always reads, once more after the refresh under way", async () => {
  const r = reader();
  r.refresh.signal("open");
  r.refresh.signal("save");
  r.refresh.signal("save");
  expect(r.started()).toBe(1);
  await r.end();
  expect(r.started()).toBe(2);
  await r.end();
  r.refresh.signal("save");
  expect(r.started()).toBe(3);
});

test("the save's read starts its own merge", async () => {
  const r = reader();
  r.refresh.signal("open");
  r.later(MERGE_MS - 1);
  r.refresh.signal("save"); // under way: once more after it
  await r.end();
  r.later(1); // MERGE_MS after the open, 1 ms after the save's read began
  await r.end();
  r.refresh.signal("return");
  expect(r.started()).toBe(2);
});

test("a refresh that fails still lets the next one start", async () => {
  let time = 0;
  let calls = 0;
  const refresh = openRefresh(
    () => {
      calls++;
      // Thrown at once, and as a rejection.
      if (calls === 1) throw new Error("offline");
      return Promise.reject(new Error("offline"));
    },
    () => time,
  );
  refresh.signal("open");
  await settle();
  time += MERGE_MS;
  refresh.signal("pull");
  refresh.signal("save"); // under way and failing: still read once more
  await settle();
  expect(calls).toBe(3);
});

test("an hour after opening makes no further request", async () => {
  vi.useFakeTimers();
  let calls = 0;
  const refresh = openRefresh(async () => {
    calls++;
  });
  refresh.signal("open");
  await vi.advanceTimersByTimeAsync(60 * 60 * 1000);
  expect(calls).toBe(1);
  expect(vi.getTimerCount()).toBe(0);
});
