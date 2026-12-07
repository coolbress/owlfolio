import { expect, test, vi } from "vitest";
import { type Register, watchForUpdate } from "./update";

// The registration as vite-plugin-pwa gives it: onNeedRefresh when a new
// version waits, onNeedReload when it has taken over, in this window or because
// another one accepted it.
function opened() {
  let events: Parameters<Register>[0] | undefined;
  const take = vi.fn(async () => {});
  const reload = vi.fn();
  let accept: (() => void) | undefined;
  watchForUpdate(
    (options) => {
      events = options;
      return take;
    },
    (offered) => {
      accept = offered;
    },
    reload,
  );
  return {
    take,
    reload,
    waiting: () => events?.onNeedRefresh(),
    takenOver: () => events?.onNeedReload(),
    offered: () => accept,
    accept: () => accept?.(),
  };
}

test("a waiting version is offered, and nothing happens until accepted", () => {
  const window = opened();
  expect(window.offered()).toBeUndefined();
  window.waiting();
  expect(window.offered()).toBeDefined();
  expect(window.take).not.toHaveBeenCalled();
  expect(window.reload).not.toHaveBeenCalled();
});

test("accepting takes the new version, then reloads", () => {
  const window = opened();
  window.waiting();
  window.accept();
  expect(window.take).toHaveBeenCalledOnce();
  window.takenOver();
  expect(window.reload).toHaveBeenCalledOnce();
});

test("a version another window accepted does not reload this one", () => {
  const window = opened();
  window.waiting();
  window.takenOver();
  expect(window.reload).not.toHaveBeenCalled();
  // Nothing waits any more, so accepting here only has to reload.
  window.accept();
  expect(window.reload).toHaveBeenCalledOnce();
  expect(window.take).not.toHaveBeenCalled();
});
