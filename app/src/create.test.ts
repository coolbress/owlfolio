import { beforeEach, expect, test } from "vitest";
import contract from "../contract.json" with { type: "json" };
import type { Checked } from "./check";
import { makeSheet, type Step } from "./create";
import { DriveError } from "./drive";
import type { Template } from "./templates";
import type { ZoneSet } from "./zone";

type Sheet = { id: string; parent: string; content: string };
// How the next call of a Drive step ends instead of answering: after doing
// the work (`after`) or before it.
type Fault = { error: unknown; after?: boolean };

// The app's Drive in memory: its folders and marked sheets, what each step
// was asked, and a fault to give once per step.
class FakeDrive {
  folders: string[] = [];
  sheets: Sheet[] = [];
  calls: string[] = [];
  faults: Partial<Record<"sheets" | "folder" | "upload", Fault>> = {};
  private next = 1;

  private async run<T>(name: "sheets" | "folder" | "upload", work: () => T) {
    this.calls.push(name);
    const fault = this.faults[name];
    delete this.faults[name];
    if (fault && !fault.after) throw fault.error;
    const done = work();
    if (fault) throw fault.error;
    return done;
  }

  api = {
    sheets: () => this.run("sheets", () => this.sheets.map((s) => s.id)),
    folder: () =>
      this.run("folder", () => {
        if (!this.folders[0]) this.folders.push(`d${this.next++}`);
        return this.folders[0] as string;
      }),
    upload: async (parent: string, workbook: Blob) => {
      const content = await workbook.text();
      return this.run("upload", () => {
        const id = `s${this.next++}`;
        this.sheets.push({ id, parent, content });
        return id;
      });
    },
  };
}

const templates = (version = contract.version): Template[] =>
  (["ko", "en"] as const).flatMap((lang) =>
    (["KRW", "USD"] as const).map((base) => ({
      lang,
      base,
      file: `owlfolio-${lang}-${base}.xlsx`,
      contractVersion: version,
      commit: "abc",
    })),
  );

let drive: FakeDrive;
let steps: Step[];
let fetched: { url: string; cache?: RequestCache }[];
let offline: boolean;
let checked: (id: string) => Checked;
let zoned: ZoneSet;
let zoneAsked: string[];
beforeEach(() => {
  zoned = { state: "set" };
  zoneAsked = [];
  drive = new FakeDrive();
  steps = [];
  fetched = [];
  offline = false;
  checked = (id) => ({ state: "made", id, locale: "ko_KR" });
});

const make = (
  choice: { language: "ko" | "en"; base: "KRW" | "USD"; zone: string } = {
    language: "ko",
    base: "KRW",
    zone: "Asia/Seoul",
  },
  list = templates(),
) =>
  makeSheet(choice, {
    templates: list,
    appPath: "/owlfolio/",
    drive: drive.api,
    check: async (id) => checked(id),
    zone: async (id, device) => {
      zoneAsked.push(`${id} ${device}`);
      return zoned;
    },
    step: (s) => steps.push(s),
    get: async (url, init) => {
      fetched.push({ url, ...(init.cache && { cache: init.cache }) });
      if (offline) throw new TypeError("Failed to fetch");
      return new Response(`workbook ${url}`);
    },
  });

test("with nothing in Drive, the chosen workbook is fetched once, uploaded into the folder, and checked", async () => {
  expect(await make()).toEqual({ state: "made", id: "s2", locale: "ko_KR" });
  expect(fetched).toEqual([
    { url: "/owlfolio/templates/owlfolio-ko-KRW.xlsx", cache: "no-store" },
  ]);
  expect(drive.sheets).toEqual([
    {
      id: "s2",
      parent: "d1",
      content: "workbook /owlfolio/templates/owlfolio-ko-KRW.xlsx",
    },
  ]);
  expect(drive.calls).toEqual(["sheets", "folder", "upload"]);
  expect(steps).toEqual(["find", "download", "upload", "check", "zone"]);
  expect(zoneAsked).toEqual(["s2 Asia/Seoul"]);
});

test("a zone Google did not keep ends creation, naming the sheet's; the sheet stays in Drive", async () => {
  zoned = { state: "notSet", sheet: "GMT+09:00" };
  expect(await make()).toEqual({ state: "zone", sheet: "GMT+09:00" });
  expect(drive.sheets).toHaveLength(1);
});

test("a zone request that fails is said at its step; a retry opens the sheet made and sets nothing", async () => {
  zoned = { state: "failed" };
  expect(await make()).toEqual({ state: "failed", step: "zone" });
  zoned = { state: "unreachable" };
  expect(await make()).toMatchObject({ state: "made", id: "s2" });
  expect(zoneAsked).toEqual(["s2 Asia/Seoul"]);
});

test("a sign-in that ended or a busy Google while the zone is set ends so", async () => {
  zoned = { state: "busy" };
  expect(await make()).toEqual({ state: "busy" });
});

test("the English dollar workbook for English and dollars", async () => {
  await make({ language: "en", base: "USD", zone: "Asia/Seoul" });
  expect(fetched.map((f) => f.url)).toEqual([
    "/owlfolio/templates/owlfolio-en-USD.xlsx",
  ]);
});

test("a made sheet whose locale could not be read is still made, without one", async () => {
  checked = (id) => ({ state: "made", id });
  expect(await make()).toEqual({ state: "made", id: "s2" });
});

test("one marked sheet is checked and opened: nothing fetched, no folder, no upload", async () => {
  drive.sheets.push({ id: "old", parent: "d0", content: "" });
  expect(await make()).toEqual({ state: "made", id: "old", locale: "ko_KR" });
  expect(fetched).toEqual([]);
  expect(drive.calls).toEqual(["sheets"]);
  expect(steps).toEqual(["find", "check"]);
});

test("several marked sheets: none is opened, and no folder is made", async () => {
  drive.sheets.push(
    { id: "a", parent: "d0", content: "" },
    { id: "b", parent: "d0", content: "" },
    { id: "c", parent: "d0", content: "" },
  );
  expect(await make()).toEqual({ state: "several", count: 3 });
  expect(drive.calls).toEqual(["sheets"]);
  expect(drive.folders).toEqual([]);
  expect(fetched).toEqual([]);
});

test("an index of another contract version: nothing is fetched or uploaded, and no folder made", async () => {
  expect(await make(undefined, templates(contract.version + 1))).toEqual({
    state: "update",
  });
  expect(fetched).toEqual([]);
  expect(drive.calls).toEqual(["sheets"]);
  expect(drive.folders).toEqual([]);
});

test("no workbook in the index for the choice: the download failed, nothing else was done", async () => {
  const onlyKrw = templates().filter((t) => t.base === "KRW");
  const usd = { language: "ko", base: "USD", zone: "Asia/Seoul" } as const;
  expect(await make(usd, onlyKrw)).toEqual({
    state: "failed",
    step: "download",
  });
  expect(fetched).toEqual([]);
  expect(drive.calls).toEqual(["sheets"]);
});

test("a check that differs is passed on, and the file is kept", async () => {
  const differ = [
    { name: "owl_base_currency" as const, sheet: "USD", app: "KRW" },
  ];
  checked = (id) => ({ state: "mismatch", id, differ });
  drive.sheets.push({ id: "old", parent: "d0", content: "" });
  expect(await make()).toEqual({ state: "mismatch", id: "old", differ });
  expect(drive.sheets).toHaveLength(1);
});

test.each([
  ["unreachable", { state: "failed", step: "check" }],
  ["failed", { state: "failed", step: "check" }],
  ["busy", { state: "busy" }],
  ["signedOut", { state: "signedOut" }],
] as const)("a check that is %s ends so", async (state, made) => {
  checked = () => ({ state });
  expect(await make()).toEqual(made);
});

test("with no network nothing is made, and the search is named", async () => {
  drive.faults.sheets = { error: new DriveError("failed", true) };
  expect(await make()).toEqual({
    state: "failed",
    step: "find",
    offline: true,
  });
  expect(drive.sheets).toEqual([]);
  expect(drive.folders).toEqual([]);
});

test("a template that cannot be fetched: nothing is uploaded, and the download is named", async () => {
  offline = true;
  expect(await make()).toEqual({
    state: "failed",
    step: "download",
    offline: true,
  });
  expect(drive.calls).toEqual(["sheets"]);
});

test.each([
  ["no network", new DriveError("failed", true), { offline: true }],
  ["a 500", new DriveError("failed"), {}],
  ["a raw error", new SyntaxError("Unexpected end of JSON input"), {}],
])(
  "upload failing with %s, then a retry: one folder, one sheet",
  async (_, error, offlineToo) => {
    drive.faults.upload = { error };
    expect(await make()).toEqual({
      state: "failed",
      step: "upload",
      ...offlineToo,
    });
    expect(drive.sheets).toEqual([]);
    expect(await make()).toMatchObject({ state: "made" });
    expect(drive.sheets).toHaveLength(1);
    expect(drive.folders).toHaveLength(1);
  },
);

test.each([
  // drive.ts gives the same for an answer lost and one cut short.
  ["lost or cut short", new DriveError("failed", true)],
  ["a 500 after the sheet was made", new DriveError("failed")],
  ["a raw error after the sheet was made", new SyntaxError("Unexpected end")],
])(
  "an upload answer %s, then a retry: the sheet is found, nothing uploaded again",
  async (_, error) => {
    drive.faults.upload = { error, after: true };
    expect(await make()).toMatchObject({ state: "failed", step: "upload" });
    expect(drive.sheets).toHaveLength(1);
    const made = await make();
    expect(made).toEqual({
      state: "made",
      id: drive.sheets[0]?.id,
      locale: "ko_KR",
    });
    expect(drive.sheets).toHaveLength(1);
    expect(drive.calls.filter((c) => c === "upload")).toHaveLength(1);
    expect(fetched).toHaveLength(1);
  },
);

test("a folder answer lost, then a retry: the folder made is used, not a second", async () => {
  drive.faults.folder = { error: new DriveError("failed", true), after: true };
  expect(await make()).toMatchObject({
    state: "failed",
    step: "upload",
    offline: true,
  });
  await make();
  expect(drive.folders).toHaveLength(1);
  expect(drive.sheets[0]?.parent).toBe(drive.folders[0]);
});

test("an ended sign-in or a busy Google ends so, at any step", async () => {
  drive.faults.upload = { error: new DriveError("signedOut") };
  expect(await make()).toEqual({ state: "signedOut" });
  drive.faults.sheets = { error: new DriveError("busy") };
  expect(await make()).toEqual({ state: "busy" });
});
