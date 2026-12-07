// A new version is offered and never taken under what is being typed: a window
// reloads only when the person accepts in it (#160).
export type Register = (options: {
  onNeedRefresh: () => void;
  onNeedReload: () => void;
}) => unknown;

// The parts of a waiting ServiceWorker used here.
export type Waiting = {
  readonly state: string;
  postMessage: (message: { type: "SKIP_WAITING" }) => void;
  addEventListener: (type: "statechange", listener: () => void) => void;
};

export function watchForUpdate(
  register: Register,
  waiting: () => Promise<Waiting | null | undefined>,
  offer: (accept: () => Promise<void>) => void,
  reload: () => void,
): void {
  // Asked when pressed, not remembered: another window may have taken that
  // version, and a later one may wait by now.
  async function accept() {
    const next = await waiting();
    if (!next) return reload();
    // Heard from the worker itself: the plugin never tells a window that no
    // worker controls yet.
    next.addEventListener("statechange", () => {
      if (next.state === "activated") reload();
    });
    next.postMessage({ type: "SKIP_WAITING" }); // the built worker listens
  }
  register({
    onNeedRefresh: () => offer(accept),
    // The plugin's own default reloads every open window.
    onNeedReload: () => {},
  });
}
