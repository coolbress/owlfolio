// The app's files in the person's Drive (#166), under the `drive.file` token:
// its folder, the sheets it made, and the upload that makes one. Every file the
// app makes carries its mark, and it finds its files by the mark, not by name.
import { Busy, type Clock, type Fetch, realClock, send } from "./request";

const FILES = "https://www.googleapis.com/drive/v3/files";
const UPLOAD = "https://www.googleapis.com/upload/drive/v3/files";
const FOLDER = "application/vnd.google-apps.folder";
const SPREADSHEET = "application/vnd.google-apps.spreadsheet";
const XLSX =
  "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet";

// Decided 2026-12-08: the folder and the sheet both carry this mark. Only this
// app sees `appProperties`; under `drive.file` a search without it lists every
// file the app ever touched.
const [MARK_KEY, MARK_VALUE] = ["owlfolioData", "1"] as const;
const MARK = { [MARK_KEY]: MARK_VALUE };
const NAME = "owlfolio";

// Why Drive gave no good answer. `offline`: no answer came at all, so there was
// no network or the answer was lost, and the request may have been done.
export class DriveError extends Error {
  constructor(
    readonly state: "signedOut" | "busy" | "failed",
    readonly offline = false,
  ) {
    super(state);
  }
}

// A file as a search answers it, with only the fields asked for.
type Seen = { id: string; name?: string; modifiedTime?: string };

// A sheet the app made, as the person picks among several: its name and when
// it last changed, as Drive says it (RFC 3339).
export type Listed = { id: string; name: string; changed: string };

export function openDrive(
  token: () => string | undefined,
  fetcher: Fetch = (url, init) => fetch(url, init),
  clock: Clock = realClock,
) {
  // With `gone`, a file not there (404) answers null instead of failing.
  async function ask(url: string, init: RequestInit = {}, gone = false) {
    const held = token();
    if (!held) throw new DriveError("signedOut");
    const headers = new Headers(init.headers);
    headers.set("Authorization", `Bearer ${held}`);
    let response: Response;
    try {
      response = await send(fetcher, url, { ...init, headers }, clock);
    } catch (error) {
      if (error instanceof Busy) throw new DriveError("busy");
      throw new DriveError("failed", true);
    }
    if (response.status === 401) throw new DriveError("signedOut");
    if (gone && response.status === 404) return null;
    if (!response.ok) throw new DriveError("failed");
    try {
      return await response.json();
    } catch {
      // The answer was cut short: the request may have been done.
      throw new DriveError("failed", true);
    }
  }

  // A made file's ID, from an answer that may lack one.
  function idOf(made: { id?: unknown }): string {
    if (typeof made?.id !== "string") throw new DriveError("failed", true);
    return made.id;
  }

  // The marked files of one kind the app can see, not in the bin, the oldest
  // first, with the fields asked. The search is anywhere in Drive: a moved or
  // renamed file keeps its mark.
  async function marked(mimeType: string, fields: string): Promise<Seen[]> {
    const q = `mimeType='${mimeType}' and appProperties has { key='${MARK_KEY}' and value='${MARK_VALUE}' } and trashed=false`;
    const orderBy = "createdTime";
    const found = await ask(
      `${FILES}?${new URLSearchParams({ q, fields, orderBy })}`,
    );
    return found.files ?? [];
  }

  const markedIds = async (mimeType: string) =>
    (await marked(mimeType, "files(id)")).map((file) => file.id);

  // The app's folder: the oldest marked one, or one made now. Decided
  // 2026-12-08: with several, the oldest, every time.
  async function folder(): Promise<string> {
    const [found] = await markedIds(FOLDER);
    if (found) return found;
    const made = await ask(`${FILES}?fields=id`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        name: NAME,
        mimeType: FOLDER,
        appProperties: MARK,
      }),
    });
    return idOf(made);
  }

  // The sheets the app made, by their mark: none, one, or several.
  const sheets = () => markedIds(SPREADSHEET);

  // Whether a remembered sheet can be opened (#184), or is in the bin (#328).
  // A binned file still opens through the API with no error (#157, experiment
  // 9), so its `trashed` is read; one deleted for good, or never this app's,
  // is gone. Only `trashed: false` opens it.
  async function stateOf(id: string): Promise<"usable" | "binned" | "gone"> {
    const url = `${FILES}/${encodeURIComponent(id)}?fields=trashed`;
    const file = await ask(url, {}, true);
    if (file?.trashed === false) return "usable";
    return file?.trashed === true ? "binned" : "gone";
  }

  // The same sheets, with what the person tells them apart by (#184).
  async function listed(): Promise<Listed[]> {
    const files = await marked(SPREADSHEET, "files(id,name,modifiedTime)");
    return files.map(({ id, name, modifiedTime }) => ({
      id,
      name: name ?? "",
      changed: modifiedTime ?? "",
    }));
  }

  // The workbook as a marked sheet in the folder, in one request that asks
  // Drive to convert it. Gives the new sheet's ID.
  async function upload(parent: string, workbook: Blob): Promise<string> {
    const boundary = `owlfolio-${crypto.randomUUID()}`;
    const meta = {
      name: NAME,
      mimeType: SPREADSHEET,
      parents: [parent],
      appProperties: MARK,
    };
    const body = new Blob([
      `--${boundary}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n`,
      JSON.stringify(meta),
      `\r\n--${boundary}\r\nContent-Type: ${XLSX}\r\n\r\n`,
      workbook,
      `\r\n--${boundary}--`,
    ]);
    const made = await ask(`${UPLOAD}?uploadType=multipart&fields=id`, {
      method: "POST",
      headers: { "Content-Type": `multipart/related; boundary=${boundary}` },
      body,
    });
    return idOf(made);
  }

  return { folder, sheets, listed, stateOf, upload };
}
