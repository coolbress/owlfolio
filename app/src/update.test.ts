import { expect, test, vi } from "vitest";
import { type Register, type Waiting, watchForUpdate } from "./update";

// A new version installed and waiting. As the built worker does, it activates
// only when told to; `activated` is the browser then saying so.
function version() {
  let listener = () => {};
  const worker = {
    state: "installed",
    postMessage: vi.fn(),
    addEventListener: (_: "statechange", heard: () => void) => {
      listener = heard;
    },
  } satisfies Waiting;
  return {
    worker,
    activated: () => {
      worker.state = "activated";
      listener();
    },
  };
}

// One open window. `waits` is the registration's waiting worker, which every
// window of the app shares.
function opened(waits: { now: Waiting | null }) {
  let events: Parameters<Register>[0] | undefined;
  const reload = vi.fn();
  let accept: (() => Promise<void>) | undefined;
  watchForUpdate(
    (options) => {
      events = options;
    },
    async () => waits.now,
    (offered) => {
      accept = offered;
    },
    reload,
  );
  return {
    reload,
    announce: () => events?.onNeedRefresh(),
    // The plugin's word that another version took this window over.
    takenOver: () => events?.onNeedReload(),
    offered: () => accept !== undefined,
    accept: async () => accept?.(),
  };
}

test("a waiting version is offered, and nothing happens until accepted", () => {
  const next = version();
  const window = opened({ now: next.worker });
  expect(window.offered()).toBe(false);
  window.announce();
  expect(window.offered()).toBe(true);
  expect(next.worker.postMessage).not.toHaveBeenCalled();
  expect(window.reload).not.toHaveBeenCalled();
});

// Also the window no worker controls yet (the first visit's), which the
// browser never tells that another version took over.
test("accepting takes the waiting version, and reloads once it runs", async () => {
  const next = version();
  const window = opened({ now: next.worker });
  window.announce();
  await window.accept();
  expect(next.worker.postMessage).toHaveBeenCalledWith({
    type: "SKIP_WAITING",
  });
  expect(window.reload).not.toHaveBeenCalled();
  next.activated();
  expect(window.reload).toHaveBeenCalledOnce();
});

test("a version another window accepted does not reload this one", async () => {
  const waits: { now: Waiting | null } = { now: version().worker };
  const window = opened(waits);
  window.announce();
  waits.now = null;
  window.takenOver();
  expect(window.reload).not.toHaveBeenCalled();
  // Nothing waits any more, so accepting here only has to reload.
  await window.accept();
  expect(window.reload).toHaveBeenCalledOnce();
});

test("a later version is taken by one press, whatever came before", async () => {
  const waits: { now: Waiting | null } = { now: version().worker };
  const window = opened(waits);
  window.announce();
  window.takenOver();
  const later = version();
  waits.now = later.worker;
  await window.accept();
  expect(later.worker.postMessage).toHaveBeenCalledOnce();
  later.activated();
  expect(window.reload).toHaveBeenCalledOnce();
});
