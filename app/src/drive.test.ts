import { beforeEach, expect, test } from "vitest";
import { DriveError, openDrive } from "./drive";
import type { Clock } from "./request";

const FOLDER = "application/vnd.google-apps.folder";
const SPREADSHEET = "application/vnd.google-apps.spreadsheet";
const TOKEN = "ya29.drive-file";
const never: Clock = { sleep: async () => {}, random: () => 0 };

type File = {
  id: string;
  name: string;
  mimeType: string;
  parents?: string[];
  appProperties?: Record<string, string>;
  // Made by this app: the only files `drive.file` shows it.
  ours: boolean;
  trashed?: boolean;
  // When it was made, for `orderBy=createdTime`.
  created?: number;
  // When it last changed, as Drive's `modifiedTime`.
  modified?: string;
  // An uploaded workbook's bytes, as text.
  content?: string;
};

type Asked = { method: string; url: string; auth: string | null };

// Drive as `drive.file` shows it: it lists only the app's own files, matching
// the query's kind, mark and bin. It records every request. `statuses` are
// answered before the real ones; `drop` does a request and loses its answer;
// `cut` does it and answers with a body cut short.
class FakeDrive {
  files: File[] = [];
  asked: Asked[] = [];
  statuses: number[] = [];
  offline = false;
  drop = false;
  cut = false;
  private next = 1;

  fetch = async (url: string, init: RequestInit = {}): Promise<Response> => {
    const method = init.method ?? "GET";
    const headers = new Headers(init.headers);
    this.asked.push({ method, url, auth: headers.get("Authorization") });
    if (this.offline) throw new TypeError("Failed to fetch");
    const status = this.statuses.shift();
    if (status) return new Response("{}", { status });
    const u = new URL(url);
    const one = /^\/drive\/v3\/files\/(.+)$/.exec(u.pathname)?.[1];
    let answer: Response;
    if (method === "GET" && one) {
      // A binned file still answers, with `trashed` (#157, experiment 9).
      const file = this.files.find((f) => f.ours && f.id === one);
      answer = file
        ? Response.json({ trashed: file.trashed ?? false })
        : new Response("{}", { status: 404 });
    } else if (method === "GET") {
      const files = this.list(u.searchParams.get("q"));
      if (u.searchParams.get("orderBy") === "createdTime") {
        files.sort((a, b) => (a.created ?? 0) - (b.created ?? 0));
      }
      answer = Response.json({
        files: files.map(({ id, name, modified }) => ({
          id,
          name,
          modifiedTime: modified,
        })),
      });
    } else if (u.pathname.startsWith("/upload/")) {
      const boundary = /boundary=(.+)$/.exec(
        headers.get("Content-Type") ?? "",
      )?.[1];
      const body = await new Response(init.body).text();
      // Each part's body, after its headers.
      const [meta, content] = body
        .split(`--${boundary}`)
        .slice(1, 3)
        .map((part) => part.split("\r\n\r\n")[1]?.replace(/\r\n$/, "") ?? "");
      answer = this.make({ ...JSON.parse(meta ?? ""), content });
    } else {
      answer = this.make(JSON.parse(String(init.body)));
    }
    if (this.drop) throw new TypeError("Failed to fetch");
    if (this.cut) return new Response('{"id": "f', { status: 200 });
    return answer;
  };

  private make(file: Omit<File, "id" | "ours">) {
    const made = { id: `f${this.next++}`, ours: true, ...file };
    this.files.push(made);
    return Response.json({ id: made.id });
  }

  private list(q: string | null) {
    const kind = /mimeType='([^']+)'/.exec(q ?? "")?.[1];
    const mark = q?.includes(
      "appProperties has { key='owlfolioData' and value='1' }",
    );
    const bin = q?.includes("trashed=false");
    return this.files.filter(
      (f) =>
        f.ours &&
        f.mimeType === kind &&
        (!mark || f.appProperties?.owlfolioData === "1") &&
        (!bin || !f.trashed),
    );
  }

  kind = (mimeType: string) =>
    this.files.filter((f) => f.mimeType === mimeType);
}

let fake: FakeDrive;
let drive: ReturnType<typeof openDrive>;
beforeEach(() => {
  fake = new FakeDrive();
  drive = openDrive(() => TOKEN, fake.fetch, never);
});

const marked = (id: string, mimeType: string, more: Partial<File> = {}) => ({
  id,
  name: "owlfolio",
  mimeType,
  appProperties: { owlfolioData: "1" },
  ours: true,
  ...more,
});

test("with no folder, one marked folder owlfolio is made, and found the next time", async () => {
  const id = await drive.folder();
  expect(fake.kind(FOLDER)).toEqual([
    {
      id,
      name: "owlfolio",
      mimeType: FOLDER,
      appProperties: { owlfolioData: "1" },
      ours: true,
    },
  ]);
  expect(await drive.folder()).toBe(id);
  expect(fake.kind(FOLDER)).toHaveLength(1);
});

test("a folder owlfolio the person made, which the app cannot see, does not stop it", async () => {
  fake.files.push({
    id: "p1",
    name: "owlfolio",
    mimeType: FOLDER,
    ours: false,
  });
  const id = await drive.folder();
  expect(id).not.toBe("p1");
  expect(fake.kind(FOLDER).map((f) => f.id)).toEqual(["p1", id]);
});

test("an app folder without the mark, as one renamed would keep, is not taken; a marked one renamed is", async () => {
  fake.files.push({ id: "u1", name: "owlfolio", mimeType: FOLDER, ours: true });
  fake.files.push(marked("m1", FOLDER, { name: "renamed" }));
  expect(await drive.folder()).toBe("m1");
});

test("the sheets found are the marked ones out of the bin: none, one, or several", async () => {
  expect(await drive.sheets()).toEqual([]);
  fake.files.push(
    marked("folder", FOLDER),
    marked("binned", SPREADSHEET, { trashed: true }),
    { id: "plain", name: "owlfolio", mimeType: SPREADSHEET, ours: true },
    marked("s1", SPREADSHEET),
  );
  expect(await drive.sheets()).toEqual(["s1"]);
  fake.files.push(marked("s2", SPREADSHEET, { name: "my sheet" }));
  expect(await drive.sheets()).toEqual(["s1", "s2"]);
});

test("the sheets listed carry each one's name and last change, the binned and unmarked left out", async () => {
  fake.files.push(
    marked("s1", SPREADSHEET, { modified: "2026-12-01T09:00:00.000Z" }),
    marked("binned", SPREADSHEET, { trashed: true }),
    { id: "plain", name: "owlfolio", mimeType: SPREADSHEET, ours: true },
    marked("moved", SPREADSHEET, {
      name: "renamed",
      parents: ["elsewhere"],
      modified: "2026-12-09T18:30:00.000Z",
    }),
  );
  expect(await drive.listed()).toEqual([
    { id: "s1", name: "owlfolio", changed: "2026-12-01T09:00:00.000Z" },
    { id: "moved", name: "renamed", changed: "2026-12-09T18:30:00.000Z" },
  ]);
});

test("a remembered sheet opens unless it is in the bin or gone, which Drive answers without an error", async () => {
  fake.files.push(
    marked("s1", SPREADSHEET),
    marked("binned", SPREADSHEET, { trashed: true }),
  );
  expect(await drive.stateOf("s1")).toBe("usable");
  expect(await drive.stateOf("binned")).toBe("binned");
  expect(await drive.stateOf("deleted")).toBe("gone");
  expect(fake.asked.map((a) => a.url)).toContain(
    "https://www.googleapis.com/drive/v3/files/s1?fields=trashed",
  );
});

test("the upload is one request that converts the workbook, as it was, into a marked sheet in the folder", async () => {
  const workbook = new Blob(["PK\u0003\u0004 the workbook"]);
  const id = await drive.upload("d1", workbook);
  expect(fake.asked).toEqual([
    {
      method: "POST",
      url: "https://www.googleapis.com/upload/drive/v3/files?uploadType=multipart&fields=id",
      auth: `Bearer ${TOKEN}`,
    },
  ]);
  expect(fake.kind(SPREADSHEET)).toEqual([
    {
      id,
      name: "owlfolio",
      mimeType: SPREADSHEET,
      parents: ["d1"],
      appProperties: { owlfolioData: "1" },
      ours: true,
      content: "PK\u0003\u0004 the workbook",
    },
  ]);
});

test("every request carries the drive.file token", async () => {
  await drive.folder();
  await drive.sheets();
  await drive.upload("d1", new Blob(["x"]));
  expect(fake.asked).toHaveLength(4);
  expect(fake.asked.every((a) => a.auth === `Bearer ${TOKEN}`)).toBe(true);
});

test("with no token nothing is asked", async () => {
  const none = openDrive(() => undefined, fake.fetch, never);
  await expect(none.folder()).rejects.toEqual(new DriveError("signedOut"));
  expect(fake.asked).toEqual([]);
});

const failure = (promise: Promise<unknown>) =>
  promise.then(
    () => undefined,
    (error: DriveError) => [error.state, error.offline],
  );

test("with no network nothing is made, and it says no answer came", async () => {
  fake.offline = true;
  expect(await failure(drive.folder())).toEqual(["failed", true]);
  expect(fake.files).toEqual([]);
});

test("a lost upload answer says no answer came, though the sheet was made", async () => {
  fake.drop = true;
  expect(await failure(drive.upload("d1", new Blob(["x"])))).toEqual([
    "failed",
    true,
  ]);
  fake.drop = false;
  expect(await drive.sheets()).toEqual([fake.kind(SPREADSHEET)[0]?.id]);
});

test("an upload answer cut short says no answer came, the same way", async () => {
  fake.cut = true;
  expect(await failure(drive.upload("d1", new Blob(["x"])))).toEqual([
    "failed",
    true,
  ]);
  expect(fake.kind(SPREADSHEET)).toHaveLength(1);
});

test("an answer without the new file's ID says no answer came", async () => {
  const empty = openDrive(
    () => TOKEN,
    async () => Response.json({}),
    never,
  );
  expect(await failure(empty.folder())).toEqual(["failed", true]);
});

test("with several marked folders the oldest is taken, every time", async () => {
  fake.files.push(
    marked("newer", FOLDER, { created: 2 }),
    marked("oldest", FOLDER, { created: 1 }),
  );
  expect(await drive.folder()).toBe("oldest");
  expect(await drive.folder()).toBe("oldest");
  expect(fake.kind(FOLDER)).toHaveLength(2);
});

test.each([
  [[401], ["signedOut", false]],
  [[500], ["failed", false]],
  [
    [429, 429, 429, 429, 429],
    ["busy", false],
  ],
])("an answer of %o is %o", async (statuses, expected) => {
  fake.statuses = statuses;
  expect(await failure(drive.sheets())).toEqual(expected);
});
