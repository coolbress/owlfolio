// When the sheet is read (#164, owner 2026-12-06): on opening or returning to
// the app, after each save, on a pull or the refresh control; never on a timer.
// One refresh is one request against Google's 60 a minute.

// Opening, returning and pulling within this long of the last start are one
// refresh (owner, 2026-12-08). A read that failed does not count: the next
// signal reads at once (owner, 2026-12-08).
export const MERGE_MS = 3000;

export type Signal = "open" | "return" | "save" | "pull";

// What a signal did, for a pull's screen (owner, 2026-12-08): "started" a read;
// "joined" one under way, and a pull's spinner stays until it ends; or nothing,
// a read having started "recent"ly and ended well, and the screen says it has
// just read. `done` settles, never rejecting, when the read that holds the
// signal ends.
export type Answer = {
  kind: "started" | "joined" | "recent";
  done: Promise<void>;
};

export function openRefresh(
  // Reads the sheet, rejecting when the read failed.
  run: () => Promise<void>,
  // A clock a change of the time of day does not move.
  now: () => number = () => performance.now(),
) {
  let started: number | undefined;
  let running = false;
  // The read under way, settling when it ends, well or not.
  let current: Promise<void> = Promise.resolve();
  // A save came while a read was under way, which may not hold it: one more
  // read follows, and this settles when that one ends.
  let again: { done: Promise<void>; end: () => void } | undefined;

  function start(): Promise<void> {
    started = now();
    running = true;
    // A `run` that throws at once still ends this refresh.
    let reading: Promise<void>;
    try {
      reading = run();
    } catch (error) {
      reading = Promise.reject(error);
    }
    current = reading
      .catch(() => {
        // What the read gave is `run`'s to show. It does not count as recent:
        // the next signal reads at once.
        started = undefined;
      })
      .finally(() => {
        running = false;
        const next = again;
        again = undefined;
        if (next) void start().then(next.end);
      });
    return current;
  }

  function signal(kind: Signal): Answer {
    // A save always reads (owner, 2026-12-08): what was saved must show.
    if (kind === "save" && running) {
      if (!again) {
        let end = () => {};
        const done = new Promise<void>((settle) => {
          end = settle;
        });
        again = { done, end };
      }
      return { kind: "joined", done: again.done };
    }
    if (kind === "save") return { kind: "started", done: start() };
    if (running) return { kind: "joined", done: current };
    if (started !== undefined && now() - started < MERGE_MS) {
      return { kind: "recent", done: Promise.resolve() };
    }
    return { kind: "started", done: start() };
  }

  return { signal };
}
