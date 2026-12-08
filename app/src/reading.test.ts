import { afterEach, expect, test, vi } from "vitest";
import { failed, openReading } from "./reading";
import { MERGE_MS } from "./refresh";
import type { Read } from "./sheets";

afterEach(() => vi.useRealTimers());

const READ: Read = {
  state: "read",
  values: { owl_total_assets: [[1234.5]] },
};

// A sheet that answers each read with the next of `answers`, and a fake clock.
function reading(answers: Read[]) {
  let time = 0;
  const asked: string[][] = [];
  let drawn = 0;
  const r = openReading({
    read: async (names) => {
      asked.push([...names]);
      return answers.shift() ?? READ;
    },
    names: () => ["owl_total_assets"],
    changed: () => {
      drawn++;
    },
    now: () => time,
  });
  return {
    r,
    asked,
    drawn: () => drawn,
    later: (ms: number) => {
      time += ms;
    },
  };
}

const settle = () => new Promise((done) => setTimeout(done, 0));

test("which reads are failures to the refresh rule", () => {
  const states = (
    [
      READ,
      { state: "other", app: 8 },
      { state: "failed" },
      { state: "busy" },
      { state: "signedOut" },
      { state: "unreachable" },
    ] as Read[]
  ).filter(failed);
  expect(states.map((r) => r.state)).toEqual([
    "failed",
    "busy",
    "signedOut",
    "unreachable",
  ]);
});

test("a good read gives the values and when they were read", async () => {
  const s = reading([READ]);
  s.later(1000);
  s.r.signal("open");
  await settle();
  expect(s.asked).toEqual([["owl_total_assets"]]);
  expect(s.r.view()).toEqual({ values: READ.values, readAt: 1000 });
  expect(s.drawn()).toBeGreaterThan(0);
});

test.each([["failed"], ["busy"], ["signedOut"], ["unreachable"]] as const)(
  "%s keeps the last values, says why, and is a failure to the merge",
  async (state) => {
    const s = reading([READ, { state }]);
    s.r.signal("open");
    await settle();
    s.later(MERGE_MS);
    s.r.signal("return");
    await settle();
    expect(s.r.view()).toEqual({
      values: READ.values,
      readAt: 0,
      problem: state,
    });
    // A failed read does not count toward the 3 s: a pull at once reads.
    expect(s.r.signal("pull").kind).toBe("started");
    await settle();
    expect(s.asked).toHaveLength(3);
    expect(s.r.view().problem).toBeUndefined();
  },
);

test("another version is an answer, not a failure: it counts toward the 3 s", async () => {
  const other: Read = { state: "other", sheet: 9, app: 8 };
  const s = reading([other]);
  s.r.signal("open");
  await settle();
  expect(s.r.view()).toEqual({ other: { sheet: 9, app: 8 } });
  expect(s.r.signal("pull").kind).toBe("recent");
});

test("a pull within 3 s of a good read says it has just read, for 3 s", async () => {
  vi.useFakeTimers();
  const s = reading([READ]);
  s.r.signal("open");
  await vi.advanceTimersByTimeAsync(0);
  expect(s.r.signal("pull").kind).toBe("recent");
  expect(s.r.view().just).toBe(true);
  await vi.advanceTimersByTimeAsync(MERGE_MS);
  expect(s.r.view().just).toBeUndefined();
  expect(s.asked).toHaveLength(1);
});

test("a pull shows it is reading until the read that holds it ends", async () => {
  let end: (read: Read) => void = () => {};
  const r = openReading({
    read: () =>
      new Promise<Read>((done) => {
        end = done;
      }),
    names: () => [],
    changed: () => {},
  });
  r.signal("open");
  r.signal("pull");
  expect(r.view().pulling).toBe(true);
  end(READ);
  await settle();
  expect(r.view().pulling).toBeUndefined();
});

test("'just read' never stays beside a newer read's failure", async () => {
  vi.useFakeTimers();
  let time = 0;
  const answers: Read[] = [READ, { state: "busy" }];
  const r = openReading({
    read: async () => answers.shift() ?? READ,
    names: () => [],
    changed: () => {},
    now: () => time,
  });
  r.signal("open");
  await vi.advanceTimersByTimeAsync(0);
  time += MERGE_MS - 1000;
  expect(r.signal("pull").kind).toBe("recent");
  // Past the 3 s from the read's start, but within the line's 3 s.
  time += 1500;
  expect(r.signal("pull").kind).toBe("started");
  await vi.advanceTimersByTimeAsync(0);
  expect(r.view()).toEqual({ values: READ.values, readAt: 0, problem: "busy" });
});

test("another signal ends 'just read'", async () => {
  const s = reading([READ]);
  s.r.signal("open");
  await settle();
  s.r.signal("pull");
  expect(s.r.view().just).toBe(true);
  s.r.signal("return");
  expect(s.r.view().just).toBeUndefined();
});

test("a read that throws is a failure the screen shows", async () => {
  const r = openReading({
    read: async () => {
      throw new Error("offline");
    },
    names: () => [],
    changed: () => {},
  });
  expect(r.signal("open").kind).toBe("started");
  await settle();
  expect(r.view()).toEqual({ problem: "failed" });
  expect(r.signal("open").kind).toBe("started");
});
