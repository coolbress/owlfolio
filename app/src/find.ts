// Which sheet the app opens (#184), on every opening, without asking for a base
// again. Decided 2026-12-06: the remembered file first; else the mark's
// search, the person picking among several; never the newest silently, since a
// second sheet made to try something would pass its figures for the real ones.
import { DriveError, type Listed, type openDrive } from "./drive";

export type Found =
  // The sheet to open and remember.
  | { state: "open"; id: string }
  // Several marked sheets: the person picks one; none is opened.
  | { state: "pick"; sheets: Listed[] }
  // No marked sheet: the only offer is making one. `binned` when the
  // remembered one is in Drive's bin (#328).
  | { state: "none"; binned?: true }
  | { state: "signedOut" }
  | { state: "busy" }
  // `offline` when no answer came at all.
  | { state: "failed"; offline?: true };

export async function findSheet(
  kept: string | undefined,
  drive: Pick<ReturnType<typeof openDrive>, "listed" | "stateOf">,
): Promise<Found> {
  try {
    const was = kept && (await drive.stateOf(kept));
    if (kept && was === "usable") return { state: "open", id: kept };
    // None remembered, or the remembered one is binned or gone: searched as
    // if none were.
    const sheets = await drive.listed();
    const [only] = sheets;
    if (sheets.length > 1) return { state: "pick", sheets };
    if (only) return { state: "open", id: only.id };
    return { state: "none", ...(was === "binned" && { binned: true }) };
  } catch (error) {
    if (!(error instanceof DriveError)) return { state: "failed" };
    if (error.state !== "failed") return { state: error.state };
    return { state: "failed", ...(error.offline && { offline: true }) };
  }
}
