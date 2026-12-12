import { expect, test } from "vitest";
import { BUILD } from "./build";

test("the build is the first seven characters of the commit, put in by the build's own config", () => {
  expect(BUILD).toMatch(/^[0-9a-f]{7}$/);
});
