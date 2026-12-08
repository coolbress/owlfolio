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

test("a read that failed does not count: the next signal reads at once", async () => {
  // Opening, the read fails, a pull a second later reads (owner, 2026-12-08).
  const time = 0;
  let calls = 0;
  const refresh = openRefresh(
    async () => {
      calls++;
      throw new Error("offline");
    },
    () => time,
  );
  refresh.signal("open");
  await settle();
  for (const kind of ["open", "return", "pull"] as const) {
    expect(refresh.signal(kind).kind).toBe("started");
    await settle();
  }
  expect(calls).toBe(4);
});

test("with no read under way a save starts one", () => {
  const r = reader();
  expect(r.refresh.signal("save").kind).toBe("started");
  expect(r.started()).toBe(1);
});

test("a started signal's done settles when its read ends", async () => {
  const r = reader();
  let ended = false;
  void r.refresh.signal("open").done.then(() => {
    ended = true;
  });
  await settle();
  expect(ended).toBe(false);
  await r.end();
  expect(ended).toBe(true);
});

test("a pull joined to a first read that fails settles without rejecting", async () => {
  let fail = () => {};
  const refresh = openRefresh(
    () =>
      new Promise<void>((_, reject) => {
        fail = () => reject(new Error("offline"));
      }),
  );
  const open = refresh.signal("open");
  const pull = refresh.signal("pull");
  expect(pull.kind).toBe("joined");
  fail();
  await expect(pull.done).resolves.toBeUndefined();
  await expect(open.done).resolves.toBeUndefined();
});

test("each signal says what it did, and when its read ends", async () => {
  const r = reader();
  let ended = false;
  const open = r.refresh.signal("open");
  expect(open.kind).toBe("started");
  const pull = r.refresh.signal("pull");
  expect(pull.kind).toBe("joined");
  void pull.done.then(() => {
    ended = true;
  });
  await settle();
  expect(ended).toBe(false); // the spinner stays
  await r.end();
  expect(ended).toBe(true);
  const recent = r.refresh.signal("pull");
  expect(recent.kind).toBe("recent");
  await recent.done;
});

test("a save during a read ends with the read that follows", async () => {
  const r = reader();
  r.refresh.signal("open");
  let ended = false;
  const save = r.refresh.signal("save");
  expect(save.kind).toBe("joined");
  void save.done.then(() => {
    ended = true;
  });
  await r.end(); // the open's read ends; the save's starts
  expect(ended).toBe(false);
  await r.end();
  expect(ended).toBe(true);
  expect(r.started()).toBe(2);
});

test("two saves during a read share one follow-up, which ends even failing", async () => {
  const ends: ((failed: boolean) => void)[] = [];
  const refresh = openRefresh(
    () =>
      new Promise<void>((done, fail) =>
        ends.push((failed) => (failed ? fail(new Error("offline")) : done())),
      ),
  );
  refresh.signal("open");
  const first = refresh.signal("save");
  const second = refresh.signal("save");
  // A pull now is held by the read under way, not by the follow-up.
  let pulled = false;
  void refresh.signal("pull").done.then(() => {
    pulled = true;
  });
  ends[0]?.(false);
  await settle();
  expect(pulled).toBe(true);
  expect(ends).toHaveLength(2);
  ends[1]?.(true);
  await Promise.all([first.done, second.done]);
  expect(ends).toHaveLength(2);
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
