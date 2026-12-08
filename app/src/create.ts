// Makes the person's sheet from the chosen template (#166), or opens the one
// the app made before. Every call starts by looking for the app's marked
// sheets, so a retry after any failure, an answer lost after the upload
// included, never makes a second sheet.
import contract from "../contract.json" with { type: "json" };
import type { Checked } from "./check";
import { DriveError, type openDrive } from "./drive";
import type { Base } from "./format";
import { type Template, templateUrl } from "./templates";
import type { Language } from "./words";

// Each step, told as it starts, so the screen can show progress. Making the
// folder is part of the upload.
export type Step = "find" | "download" | "upload" | "check";

export type Made =
  // The sheet to keep; a locale only when it could be read.
  | Extract<Checked, { state: "made" }>
  // The sheet found or made is not of this version, language or base.
  | Extract<Checked, { state: "mismatch" }>
  // More than one sheet carries the mark: none is opened, nothing is made.
  | { state: "several"; count: number }
  // The index's workbook is of another contract version: nothing was
  // downloaded or uploaded; the app needs updating.
  | { state: "update" }
  | { state: "signedOut" }
  | { state: "busy" }
  // The step that failed; `offline` when no answer came at all.
  | { state: "failed"; step: Step; offline?: true };

export type Needs = {
  templates: readonly Template[];
  // The path the app is served under, for the template's address.
  appPath: string;
  drive: ReturnType<typeof openDrive>;
  check: (id: string) => Promise<Checked>;
  step?: (step: Step) => void;
  // How the workbook is fetched: fetch, in the app.
  get?: (url: string, init: RequestInit) => Promise<Response>;
};

export async function makeSheet(
  choice: { language: Language; base: Base },
  needs: Needs,
): Promise<Made> {
  let step: Step = "find";
  const begin = (next: Step) => {
    step = next;
    needs.step?.(next);
  };
  try {
    begin("find");
    const found = await needs.drive.sheets();
    if (found.length > 1) return { state: "several", count: found.length };
    let id = found[0];
    if (!id) {
      const template = needs.templates.find(
        (t) => t.lang === choice.language && t.base === choice.base,
      );
      // No workbook to download for this choice: said as the download's.
      if (!template) return { state: "failed", step: "download" };
      if (template.contractVersion !== contract.version) {
        return { state: "update" };
      }
      begin("download");
      const workbook = await download(template, needs);
      begin("upload");
      id = await needs.drive.upload(await needs.drive.folder(), workbook);
    }
    begin("check");
    const checked = await needs.check(id);
    if (checked.state === "unreachable" || checked.state === "failed") {
      return { state: "failed", step };
    }
    return checked;
  } catch (error) {
    if (!(error instanceof DriveError)) return { state: "failed", step };
    if (error.state !== "failed") return { state: error.state };
    return { state: "failed", step, ...(error.offline && { offline: true }) };
  }
}

// The chosen workbook, fetched now past every cache and kept nowhere but in
// memory until it is uploaded.
async function download(template: Template, needs: Needs): Promise<Blob> {
  const url = templateUrl(
    needs.appPath,
    [template],
    template.lang,
    template.base,
  );
  if (!url) throw new DriveError("failed");
  const get = needs.get ?? ((u, init) => fetch(u, init));
  let response: Response;
  try {
    response = await get(url, { cache: "no-store" });
  } catch {
    throw new DriveError("failed", true);
  }
  if (!response.ok) throw new DriveError("failed");
  return response.blob();
}
