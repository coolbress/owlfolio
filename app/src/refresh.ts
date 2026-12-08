// When the sheet is read (#164, owner 2026-12-06): on opening or returning to
// the app, after each save, on a pull or the refresh control; never on a timer.
// One refresh is one request against Google's 60 a minute.

// Opening, returning and pulling within this long of the last start are one
// refresh (owner, 2026-12-08).
export const MERGE_MS = 3000;

export type Signal = "open" | "return" | "save" | "pull";

export function openRefresh(
  run: () => Promise<void>,
  // A clock a change of the time of day does not move.
  now: () => number = () => performance.now(),
) {
  let started: number | undefined;
  let running = false;
  // A save came while a refresh was under way: that one may not hold it.
  let again = false;

  function start() {
    started = now();
    running = true;
    // A `run` that throws at once still ends this refresh.
    let reading: Promise<void>;
    try {
      reading = run();
    } catch (error) {
      reading = Promise.reject(error);
    }
    reading
      .catch(() => {
        // What the read gave is `run`'s to show; the next signal tries again.
      })
      .finally(() => {
        running = false;
        if (again) {
          again = false;
          start();
        }
      });
  }

  function signal(kind: Signal) {
    // A save always reads (owner, 2026-12-08): what was saved must show.
    if (kind === "save") {
      if (running) again = true;
      else start();
      return;
    }
    if (running) return;
    if (started !== undefined && now() - started < MERGE_MS) return;
    start();
  }

  return { signal };
}
