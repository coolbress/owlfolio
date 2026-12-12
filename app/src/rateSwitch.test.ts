import { expect, test } from "vitest";
import type { Values } from "./homeFigures";
import { ratesOn, ratesSwitchMissing, setRatesSwitch } from "./rateSwitch";
import type { Value } from "./sheets";
import type { Edited } from "./write";

const values = (cell?: Value | "missing"): Values => ({
  owl_save_rates: cell === "missing" ? "missing" : [[cell ?? null]],
});

test("the switch is off only when the sheet's cell reads false", () => {
  expect(ratesOn(values(false))).toBe(false);
  expect(ratesOn(values(true))).toBe(true);
  // Nothing in the cell, or no cell at all, counts as on (#3).
  expect(ratesOn(values())).toBe(true);
  expect(ratesOn(values("missing"))).toBe(true);
  expect(ratesOn({})).toBe(true);
  expect(ratesSwitchMissing(values("missing"))).toBe(true);
  expect(ratesSwitchMissing(values(true))).toBe(false);
  // A read that has not asked for it says nothing of it.
  expect(ratesSwitchMissing({})).toBe(false);
});

function turning(answer: Edited, cell: Value | "missing" = true) {
  const calls: unknown[][] = [];
  const done = (on: boolean) =>
    setRatesSwitch(
      {
        update: async (...args) => {
          calls.push(args);
          return answer;
        },
      },
      values(cell),
      on,
    );
  return { done, calls };
}

test("turning it off writes false to the cell, given what was read", async () => {
  const { done, calls } = turning({
    state: "edited",
    index: 0,
    row: [false],
    differs: [],
  });
  expect(await done(false)).toEqual({ state: "set" });
  expect(calls).toEqual([["owl_save_rates", 0, [true], [false]]]);
});

test("a cell left empty is given as it was read, no value", async () => {
  const { done, calls } = turning(
    { state: "edited", index: 0, row: [false], differs: [] },
    null,
  );
  await done(false);
  expect(calls).toEqual([["owl_save_rates", 0, [null], [false]]]);
});

test("without the switch's name nothing is written", async () => {
  const { done, calls } = turning(
    { state: "edited", index: 0, row: [false], differs: [] },
    "missing",
  );
  expect(await done(false)).toEqual({ state: "missing" });
  expect(calls).toEqual([]);
});

test("a cell that changed since the read, a running save, another version and trouble are each told apart", async () => {
  const changed = turning({
    state: "changed",
    rows: [{ index: 0, cells: [false] }],
  });
  expect(await changed.done(false)).toEqual({ state: "changed" });
  expect(await turning({ state: "saving" }).done(false)).toEqual({
    state: "busy",
  });
  expect(await turning({ state: "other", app: 8 }).done(false)).toEqual({
    state: "other",
  });
  for (const state of ["signedOut", "busy", "unreachable", "failed"] as const) {
    expect(await turning({ state }).done(false)).toEqual({ state: "failed" });
  }
  // A write that read back otherwise did not take.
  const differs = turning({
    state: "edited",
    index: 0,
    row: [true],
    differs: ["J7"],
  });
  expect(await differs.done(false)).toEqual({ state: "failed" });
});

test("a write that throws is a failure, not a crash", async () => {
  const done = await setRatesSwitch(
    {
      update: async () => {
        throw new Error("no");
      },
    },
    values(true),
    false,
  );
  expect(done).toEqual({ state: "failed" });
});
