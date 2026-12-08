// What the screens know of the sheet (#164): the last values read and when,
// and why the last read gave none. It joins the reader (sheets.ts) and the
// refresh rule (refresh.ts).
import { type Answer, MERGE_MS, openRefresh, type Signal } from "./refresh";
import type { Read, Value } from "./sheets";

// Why the last read gave nothing new. Each is a failure to the refresh rule, so
// the next signal reads at once; the last values stay.
export type Problem = "failed" | "busy" | "signedOut" | "unreachable";

export type SheetView = {
  values?: Record<string, Value[][] | "missing">;
  // When the values were read, in ms since 1970. Decided 2026-12-08: Home's
  // ticket shows it.
  readAt?: number;
  // Another contract version, or none: the sheet is refused.
  other?: { sheet?: number; app: number };
  problem?: Problem;
  // A pull came within 3 s of a good read: the screen says it has just read.
  just?: true;
  // A pull's read is under way.
  pulling?: true;
};

const PROBLEMS: readonly Read["state"][] = [
  "failed",
  "busy",
  "signedOut",
  "unreachable",
] satisfies Problem[];

// Whether a read failed, for the refresh rule: `other` is an answer, and the
// reader asks nothing more of that sheet.
export const failed = (read: Read): read is Read & { state: Problem } =>
  PROBLEMS.includes(read.state);

export function openReading({
  read,
  names,
  changed,
  now,
}: {
  read: (names: readonly string[]) => Promise<Read>;
  // The names the screen shown needs.
  names: () => readonly string[];
  // The view changed: draw again.
  changed: () => void;
  // One clock for tests; by default the time of day for `readAt` and a clock
  // the time of day does not move for the 3 s.
  now?: () => number;
}) {
  let view: SheetView = {};
  let justUntil: ReturnType<typeof setTimeout> | undefined;

  function set(next: SheetView) {
    view = next;
    changed();
  }

  const refresh = openRefresh(async () => {
    let answer: Read;
    try {
      answer = await read(names());
    } catch {
      answer = { state: "failed" };
    }
    if (answer.state === "read") {
      const { values } = answer;
      set({ values, readAt: (now ?? Date.now)() });
    } else if (answer.state === "other") {
      const { state: _, ...other } = answer;
      set({ other });
    } else {
      set({ ...view, problem: answer.state });
    }
    // The refresh rule counts a rejected read as failed.
    if (failed(answer)) throw new Error(answer.state);
  }, now);

  function signal(kind: Signal): Answer {
    // "Just refreshed." lasts until the next signal, at most.
    clearTimeout(justUntil);
    const { just, ...rest } = view;
    const answer = refresh.signal(kind);
    if (kind === "pull" && answer.kind === "recent") {
      set({ ...rest, just: true });
      justUntil = setTimeout(() => {
        const { just: _, ...shown } = view;
        set(shown);
      }, MERGE_MS);
    } else if (kind === "pull") {
      set({ ...rest, pulling: true });
      void answer.done.then(() => {
        const { pulling: _, ...shown } = view;
        set(shown);
      });
    } else if (just) {
      set(rest);
    }
    return answer;
  }

  return { signal, view: () => view };
}
