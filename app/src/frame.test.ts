import { expect, test } from "vitest";
import contract from "../contract.json" with { type: "json" };
import { type Facts, openFrame, type Screen } from "./frame";

const NOT_SIGNED_IN: Facts = { signedIn: false };
const NO_SHEET: Facts = { signedIn: true };
const OPEN: Facts = { signedIn: true, sheetVersion: contract.version };
const OTHER: Facts = { signedIn: true, sheetVersion: contract.version + 1 };

// A tab's history as a browser keeps it: the app's first address is entry 0, so
// "back" there leaves the app.
function phone(hash = "") {
  const entries = [{ state: null as unknown, hash }];
  let at = 0;
  let popped = () => {};
  const go = (steps: number) => {
    if (steps === 0) throw new Error("the page is loaded anew");
    if (entries[at + steps] === undefined) return;
    at += steps;
    popped();
  };
  return {
    location: {
      get hash() {
        return entries[at]?.hash ?? "";
      },
    },
    history: {
      get state() {
        return entries[at]?.state;
      },
      get length() {
        return entries.length;
      },
      pushState(state: unknown, _: string, url: string) {
        entries.splice(++at, entries.length, { state, hash: url });
      },
      replaceState(state: unknown, _: string, url: string) {
        entries[at] = { state, hash: url };
      },
      go,
    },
    addEventListener(_: "popstate", listener: () => void) {
      popped = listener;
    },
    back: () => go(-1),
    // The address changed by hand: a new entry with no state, or the same
    // entry without its state when the address is the one it has.
    type(hash: string) {
      const same = entries[at]?.hash === hash;
      if (!same) at += 1;
      entries.splice(at, same ? 1 : entries.length, { state: null, hash });
      popped();
    },
    // How many times "back" stays in the app.
    behind: () => at,
  };
}

// `world.facts` is read afresh each time, so a test can change it after opening.
function open(facts: Facts, hash = "", browser = phone(hash)) {
  const shown: Screen[] = [];
  const read: string[] = [];
  const world = { facts, unsaved: false, asked: 0 };
  const frame = openFrame(
    browser,
    () => world.facts,
    (fragment) => read.push(fragment),
    (screen) => shown.push(screen),
    {
      unsaved: () => world.unsaved,
      ask: () => {
        world.asked += 1;
      },
    },
  );
  return { ...frame, browser, read, world, shown, screen: () => shown.at(-1) };
}

test.each([
  [NOT_SIGNED_IN, "start"],
  [NO_SHEET, "currency"],
  [{ signedIn: true, finding: true }, "find"],
  [OPEN, "home"],
  [OTHER, "version"],
])("%j opens the %s screen, at its own address", (facts, screen) => {
  const app = open(facts);
  expect(app.screen()).toBe(screen);
  expect(app.browser.location.hash).toBe(`#/${screen}`);
  expect(app.browser.behind()).toBe(0);
});

test.each(["home", "add", "trades", "settings"])(
  "#/%s opens that screen when a sheet is open",
  (screen) => {
    expect(open(OPEN, `#/${screen}`).screen()).toBe(screen);
  },
);

test("an address the facts do not allow shows the screen they do", () => {
  const app = open(NOT_SIGNED_IN, "#/trades");
  expect(app.screen()).toBe("start");
  expect(app.browser.location.hash).toBe("#/start");
});

test.each(["#/nowhere", "#/start", "#nowhere"])(
  "with a sheet open, %s is Home",
  (hash) => {
    expect(open(OPEN, hash).screen()).toBe("home");
  },
);

test.each(["trades", "settings", "holdings", "gains", "watch"] as const)(
  "back on %s goes to Home, and back on Home leaves the app",
  (screen) => {
    const app = open(OPEN);
    app.go(screen);
    expect(app.screen()).toBe(screen);
    app.browser.back();
    expect(app.screen()).toBe("home");
    expect(app.browser.behind()).toBe(0);
  },
);

test("moving between Trades and Settings leaves one step to Home", () => {
  const app = open(OPEN);
  app.go("trades");
  app.go("settings");
  app.go("trades");
  expect(app.browser.behind()).toBe(1);
  app.browser.back();
  expect(app.screen()).toBe("home");
});

test("choosing Home leaves nothing to go back to", () => {
  const app = open(OPEN);
  app.go("settings");
  app.go("home");
  expect(app.screen()).toBe("home");
  expect(app.browser.behind()).toBe(0);
});

test("choosing the screen already shown adds no step", () => {
  const app = open(OPEN);
  app.go("home");
  app.go("trades");
  app.go("trades");
  expect(app.browser.behind()).toBe(1);
});

test.each(["home", "trades"] as const)(
  "back on add-a-trade returns to %s",
  (from) => {
    const app = open(OPEN);
    app.go(from);
    app.go("add");
    expect(app.screen()).toBe("add");
    app.browser.back();
    expect(app.screen()).toBe(from);
  },
);

test.each(["home", "trades"] as const)(
  "leaving add-a-trade after a save returns to %s, one step as back takes",
  (from) => {
    const app = open(OPEN);
    app.go(from);
    app.go("add");
    app.leaveForm();
    expect(app.screen()).toBe(from);
    expect(app.browser.behind()).toBe(from === "home" ? 0 : 1);
  },
);

test.each(["home", "trades"] as const)(
  "back off a form with unsaved input over %s stays on it and asks; its own leave goes",
  (from) => {
    const app = open(OPEN);
    app.go(from);
    app.go("add");
    const shown = app.shown.length;
    app.world.unsaved = true;
    app.browser.back();
    expect(app.world.asked).toBe(1);
    expect(app.shown.length).toBe(shown);
    expect(app.browser.location.hash).toBe("#/add");
    expect(app.browser.behind()).toBe(from === "home" ? 1 : 2);
    // The person chose to leave: the app's own step is not held.
    app.leaveForm();
    expect(app.screen()).toBe(from);
    expect(app.world.asked).toBe(1);
  },
);

test("back off a form with nothing unsaved leaves at once", () => {
  const app = open(OPEN);
  app.go("add");
  app.browser.back();
  expect(app.screen()).toBe("home");
  expect(app.world.asked).toBe(0);
});

test("leaving add-a-trade from another screen changes nothing", () => {
  const app = open(OPEN);
  app.go("trades");
  app.leaveForm();
  expect(app.screen()).toBe("trades");
  expect(app.browser.behind()).toBe(1);
});

test.each(["trades", "settings"] as const)(
  "from add-a-trade over Trades, choosing %s still leaves one step to Home",
  (to) => {
    const app = open(OPEN);
    app.go("trades");
    app.go("add");
    app.go(to);
    expect(app.screen()).toBe(to);
    expect(app.browser.behind()).toBe(1);
    app.browser.back();
    expect(app.screen()).toBe("home");
  },
);

test("a trade opened from Trades goes back to it, and back with input asks", () => {
  const app = open({ ...OPEN, editing: true });
  app.go("trades");
  app.go("edit");
  expect(app.screen()).toBe("edit");
  expect(app.browser.behind()).toBe(2);
  app.world.unsaved = true;
  app.browser.back();
  expect(app.world.asked).toBe(1);
  expect(app.browser.location.hash).toBe("#/edit");
  // Two steps at once, as the browser's list of pages takes: undone whole.
  app.browser.history.go(-2);
  expect(app.world.asked).toBe(2);
  expect(app.browser.location.hash).toBe("#/edit");
  app.leaveForm();
  expect(app.screen()).toBe("trades");
  expect(app.browser.behind()).toBe(1);
});

test("with no trade open, the edit screen's address is Trades", () => {
  const typed = open(OPEN, "#/edit");
  expect(typed.screen()).toBe("trades");
  expect(typed.browser.location.hash).toBe("#/trades");
  expect(typed.browser.behind()).toBe(1);
  // "Forward" to a trade left: back on the Trades it was opened from.
  const app = open({ ...OPEN, editing: true });
  app.go("trades");
  app.go("edit");
  app.browser.back();
  app.world.facts = OPEN;
  app.browser.history.go(1);
  expect(app.screen()).toBe("trades");
  expect(app.browser.behind()).toBe(1);
});

test.each(["#/edit", "#/settings"])(
  "after %s typed over Trades, two steps back off a form with input ask, and its leave goes",
  (typed) => {
    const app = open(OPEN);
    app.go("trades");
    app.browser.type(typed);
    const under = typed === "#/edit" ? "trades" : "settings";
    expect(app.screen()).toBe(under);
    expect(app.browser.location.hash).toBe(`#/${under}`);
    app.go("add");
    app.world.unsaved = true;
    app.browser.history.go(-2);
    expect(app.world.asked).toBe(1);
    expect(app.browser.location.hash).toBe("#/add");
    expect(app.browser.behind()).toBe(3);
    app.leaveForm();
    expect(app.screen()).toBe(under);
    expect(app.browser.behind()).toBe(2);
    app.world.unsaved = false;
    app.go("home");
    expect(app.browser.behind()).toBe(0);
  },
);

test.each(["#/trades", "#/edit", "#/nowhere"])(
  "%s typed over a form with input stays on it and asks",
  (typed) => {
    const app = open(OPEN);
    app.go("add");
    app.world.unsaved = true;
    app.browser.type(typed);
    expect(app.world.asked).toBe(1);
    expect(app.browser.location.hash).toBe("#/add");
    app.leaveForm();
    expect(app.screen()).toBe("home");
    expect(app.browser.behind()).toBe(0);
  },
);

test("the address shown, typed again, adds no step", () => {
  const app = open(OPEN);
  app.go("trades");
  app.browser.type("#/trades");
  expect(app.screen()).toBe("trades");
  app.go("home");
  expect(app.browser.behind()).toBe(0);
});

test.each([
  [NOT_SIGNED_IN, "start"],
  [OTHER, "version"],
])("when the facts become %j above Home, back leaves", (facts, screen) => {
  const app = open(OPEN);
  app.go("trades");
  app.go("add");
  app.world.facts = facts;
  app.refresh();
  expect(app.screen()).toBe(screen);
  expect(app.browser.location.hash).toBe(`#/${screen}`);
  expect(app.browser.behind()).toBe(0);
});

test("a screen opened by its address has Home behind it", () => {
  const app = open(OPEN, "#/trades");
  app.browser.back();
  expect(app.screen()).toBe("home");
  expect(app.browser.behind()).toBe(0);
});

test("a reload keeps the history it had", () => {
  const first = open(OPEN);
  first.go("trades");
  const again = open(OPEN, "", first.browser);
  expect(again.screen()).toBe("trades");
  expect(again.browser.behind()).toBe(1);
});

test.each([
  "access_token=abc&state=1",
  "error=access_denied&state=1",
  "state=1&access_token=abc",
  "state=1&error=access_denied",
])("#%s goes to the sign-in's reader, not to the router", (fragment) => {
  const app = open(NOT_SIGNED_IN, `#${fragment}`);
  expect(app.read).toEqual([fragment]);
  expect(app.screen()).toBe("start");
  expect(app.browser.location.hash).toBe("#/start");
});

test("the facts are read after the sign-in's reader has run", () => {
  let facts = NOT_SIGNED_IN;
  const shown: Screen[] = [];
  openFrame(
    phone("#access_token=abc"),
    () => facts,
    () => {
      facts = NO_SHEET;
    },
    (screen) => shown.push(screen),
  );
  expect(shown).toEqual(["currency"]);
});

test("an ordinary address is not given to the sign-in's reader", () => {
  expect(open(OPEN, "#/trades").read).toEqual([]);
});

test("facts that change are shown on refresh, with no new step", () => {
  const app = open(NOT_SIGNED_IN);
  app.world.facts = OPEN;
  app.refresh();
  expect(app.screen()).toBe("home");
  expect(app.browser.behind()).toBe(0);
});
