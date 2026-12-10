import { expect, test } from "vitest";
import { DriveError, type Listed } from "./drive";
import { findSheet } from "./find";

// Drive as the finder sees it: the sheets the mark's search lists (out of the
// bin), and which remembered IDs still open. It records what was asked.
function fakeDrive(listed: Listed[], usable: string[] = []) {
  const asked: string[] = [];
  return {
    asked,
    listed: async () => {
      asked.push("listed");
      return listed;
    },
    usable: async (id: string) => {
      asked.push(`usable ${id}`);
      return usable.includes(id);
    },
  };
}

const sheet = (id: string, name = "owlfolio", changed = "2026-12-01") => ({
  id,
  name,
  changed,
});

test("with none remembered and one marked sheet, moved or renamed, it opens", async () => {
  const drive = fakeDrive([sheet("s1", "renamed")]);
  expect(await findSheet(undefined, drive)).toEqual({
    state: "open",
    id: "s1",
  });
});

test("with none remembered and two marked sheets, both are listed with name and last change, and neither opens", async () => {
  const two = [
    sheet("s1", "owlfolio", "2026-11-02T08:00:00.000Z"),
    sheet("s2", "trying", "2026-12-09T18:30:00.000Z"),
  ];
  expect(await findSheet(undefined, fakeDrive(two))).toEqual({
    state: "pick",
    sheets: two,
  });
});

test("a remembered sheet that still opens is opened without a search", async () => {
  const drive = fakeDrive([sheet("s1"), sheet("s2")], ["s2"]);
  expect(await findSheet("s2", drive)).toEqual({ state: "open", id: "s2" });
  expect(drive.asked).toEqual(["usable s2"]);
});

test("a remembered sheet in the bin is not opened: the search runs as if none were remembered", async () => {
  // The search leaves the binned one out; the other is found.
  const drive = fakeDrive([sheet("s2")]);
  expect(await findSheet("binned", drive)).toEqual({ state: "open", id: "s2" });
  expect(drive.asked).toEqual(["usable binned", "listed"]);
});

test("with no marked sheet the only offer is making one", async () => {
  expect(await findSheet("binned", fakeDrive([]))).toEqual({ state: "none" });
});

test.each([
  [new DriveError("signedOut"), { state: "signedOut" }],
  [new DriveError("busy"), { state: "busy" }],
  [new DriveError("failed", true), { state: "failed", offline: true }],
  [new DriveError("failed"), { state: "failed" }],
])(
  "a search that fails with %o says %o, and opens nothing",
  async (error, said) => {
    const drive = {
      usable: async () => false,
      listed: async () => Promise.reject(error),
    };
    expect(await findSheet(undefined, drive)).toEqual(said);
  },
);
