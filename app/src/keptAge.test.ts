import { expect, test } from "vitest";
import { stillKept } from "./keptAge";

const hour = 60 * 60 * 1000;

test("input kept counts for one hour either side of now (#381)", () => {
  const now = 1_000_000_000;
  expect(stillKept(now - hour, now)).toBe(true);
  expect(stillKept(now - hour - 1, now)).toBe(false);
  // The clock set back a little after keeping: what was just typed stays.
  expect(stillKept(now + 5_000, now)).toBe(true);
  // Set back further than the hour: its age cannot be told, so it is dropped.
  expect(stillKept(now + hour + 1, now)).toBe(false);
  // Kept before input carried its time: its age cannot be told either.
  expect(stillKept(undefined, now)).toBe(false);
  expect(stillKept("then", now)).toBe(false);
});
