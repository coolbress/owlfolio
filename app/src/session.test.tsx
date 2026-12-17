import { readFileSync, writeFileSync } from "node:fs";
import { renderToString } from "preact-render-to-string";
import { afterAll, afterEach, beforeEach, expect, test, vi } from "vitest";
import { App } from "./App";
import type { Sheet } from "./bases";
import type { Made } from "./create";
import { keptEdit } from "./editForm";
import type { Found } from "./find";
import { GAINS_NAMES, HOME_NAMES } from "./homeFigures";
import { CHECK_MS } from "./missing";
import { RATE_NAMES } from "./rates";
import { MERGE_MS } from "./refresh";
import { openSession, type SheetFile, type View } from "./session";
import type { Read, Value } from "./sheets";
import type { Template } from "./templates";
import { todayIn } from "./trade";
import { FORM_NAMES } from "./tradeLists";
import { TRADE_NAMES } from "./trades";
import type { Checked, Edited, Given, Ided, Rated, Split } from "./write";

let kept: Map<string, string>;
// The pages drawn, while a test records them.
let drawn: string[] | undefined;
// Drive never answers: the screen must not wait for the account's address,
// and the search for the sheet stays under way.
const drive = vi.fn((_url: string) => new Promise(() => {}));
// The requests for the account's address.
const abouts = () =>
  drive.mock.calls.filter(([url]) => url.includes("/drive/v3/about"));

function storage(into: Map<string, string>) {
  return {
    getItem: (key: string) => into.get(key) ?? null,
    setItem: (key: string, value: string) => into.set(key, value),
    removeItem: (key: string) => into.delete(key),
  };
}

beforeEach(() => {
  kept = new Map();
  vi.stubGlobal("localStorage", storage(kept));
  vi.stubGlobal("sessionStorage", storage(new Map()));
  vi.stubGlobal("navigator", { languages: ["ko-KR"] });
  vi.stubGlobal("document", { title: "", documentElement: { lang: "" } });
  drive.mockClear();
  vi.stubGlobal("fetch", drive);
});
afterEach(() => vi.unstubAllGlobals());

// The app opened at an address, as far as its screen goes.
// Without `ready`, the session reads the repository's own client ID.
// `length` is how many entries the tab's history has, this page the last.
// The template index never arrives unless a test gives one; given with a
// `create`, the sheet is made by it instead of in Drive.
function open(
  hash = "",
  ready?: boolean,
  length = 1,
  load: Sheet["load"] | Sheet = () => new Promise(() => {}),
  file?: SheetFile,
) {
  let url = hash;
  let visible: (() => void) | undefined;
  const document = {
    visibilityState: "visible",
    addEventListener: (_: string, listener: () => void) => {
      visible = listener;
    },
  };
  let view: View | undefined;
  const left: string[] = [];
  const how: string[] = [];
  const gone: number[] = [];
  let pageshow: ((event: { persisted: boolean }) => void) | undefined;
  let popstate: (() => void) | undefined;
  // The entries the app pushed above the first, for a step back to land on.
  const above: { state: unknown; url: string }[] = [];
  const ahead: { state: unknown; url: string }[] = [];
  const browser = {
    location: {
      get hash() {
        return url;
      },
    },
    history: {
      state: null as unknown,
      length,
      pushState(state: unknown, _: string, to: string) {
        above.push({ state: this.state, url });
        this.state = state;
        url = to;
      },
      replaceState(state: unknown, _: string, to: string) {
        this.state = state;
        url = to;
      },
      go: (steps?: number) => {
        gone.push(steps ?? 0);
      },
    },
    addEventListener: (
      type: string,
      listener: (event: { persisted: boolean }) => void,
    ) => {
      if (type === "pageshow") pageshow = listener;
      if (type === "popstate") popstate = () => listener({ persisted: false });
    },
    document,
  };
  const session = openSession(
    browser,
    (next) => {
      view = next;
      drawn?.push(renderToString(<App {...next} />));
    },
    (to, by) => {
      left.push(to);
      how.push(by);
    },
    ready,
    typeof load === "function" ? { load } : load,
    file,
  );
  const now = () => {
    if (!view) throw new Error("nothing was drawn");
    return view;
  };
  return {
    ...session,
    left,
    how,
    gone,
    // The browser showing this page again; `persisted` when kept as it was.
    shown: (persisted: boolean) => pageshow?.({ persisted }),
    // The app coming back into view from another app.
    back: () => visible?.(),
    // The browser carrying out the last step back the app asked for.
    stepBack: () => {
      const to = above.pop();
      if (!to) return;
      ahead.push({ state: browser.history.state, url });
      browser.history.state = to.state;
      url = to.url;
      popstate?.();
    },
    // The browser carrying out a step forward the app asked for.
    stepForward: () => {
      const to = ahead.pop();
      if (!to) return;
      above.push({ state: browser.history.state, url });
      browser.history.state = to.state;
      url = to.url;
      popstate?.();
    },
    now,
    hash: () => url,
    html: () => renderToString(<App {...now()} />),
  };
}

// A sign-in tapped on a page of the app, and Google's answer to it.
function tap(more = "access_token=ya29.secret&expires_in=3599", length = 1) {
  const page = open("", undefined, length);
  page.now().signIn?.();
  const state = new URL(page.left[0] ?? "").searchParams.get("state");
  return { page, hash: `#state=${state}&${more}` };
}

const answer = (more?: string) => tap(more).hash;

test("a good return is signed in, with no token left in the address", () => {
  const app = open(answer());
  // Signed in, the app looks for the sheet (#184).
  expect(app.now().screen).toBe("find");
  expect(app.hash()).toBe("#/find");
  expect(app.html()).toContain('<p role="status">내 시트를 찾는 중…</p>');
  expect(app.held()).toMatchObject({
    token: "ya29.secret",
    expiresAt: expect.any(Number),
  });
  // The account's address is asked for.
  expect(abouts()).toHaveLength(1);
  expect([...kept.values()].join()).not.toContain("ya29.secret");
});

test.each([
  [
    "#state=not-ours&access_token=ya29.secret&expires_in=3599",
    "로그인하지 못했습니다. 다시 시도해 주세요.",
  ],
  ["#error=access_denied", "로그인을 취소했습니다."],
])("%s returns to the start screen saying so", (hash, sentence) => {
  const app = open(hash);
  expect(app.now().screen).toBe("start");
  expect(app.held()).toBeUndefined();
  expect(app.html()).toContain(`<p role="alert">${sentence}</p>`);
  expect(app.html()).toContain("Google로 로그인</button>");
});

test("choosing English redraws the screen and keeps the choice", () => {
  const app = open("#error=access_denied");
  app.now().choose("en");
  expect(app.html()).toContain("Sign-in was cancelled.");
  expect(app.html()).toContain("Sign in with Google</button>");
  // The next opening is in English too.
  expect(open().now().language).toBe("en");
});

test("Settings: the language chosen is shown and kept, and following the device removes it", () => {
  const app = open();
  expect(app.now().choice).toBeUndefined();
  app.now().choose("en");
  expect(app.now().choice).toBe("en");
  expect(kept.get("owlfolio.language")).toBe("en");
  // The device is Korean: following it shows Korean and keeps nothing.
  app.now().choose(null);
  expect(app.now().language).toBe("ko");
  expect(app.now().choice).toBeUndefined();
  expect(kept.has("owlfolio.language")).toBe(false);
  expect(open().now().choice).toBeUndefined();
});

test("Settings: changing the app's language sends no request and leaves the sheet's language", async () => {
  const sheet = known([
    {
      state: "read",
      values: { owl_language: [["ko"]], owl_base_currency: [["KRW"]] },
    },
  ]);
  const app = open(answer(), undefined, 1, undefined, sheet.file);
  await settle();
  const before = drive.mock.calls.length;
  app.now().choose("en");
  app.now().choose(null);
  expect(drive.mock.calls).toHaveLength(before);
  expect(sheet.tokens).toHaveLength(1);
  expect(app.now().sheet?.values?.owl_language).toEqual([["ko"]]);
});

test("Settings: the address kept at sign-in is given, and signing out forgets it", () => {
  kept.set("owlfolio.account", "one@example.com");
  const app = open(answer());
  expect(app.now().account).toBe("one@example.com");
  app.now().signOut();
  expect(app.now().account).toBeUndefined();
  expect(kept.has("owlfolio.account")).toBe(false);
});

test("with the app's client ID the button can be pressed", () => {
  const app = open();
  expect(app.html()).toContain(
    '<button type="button" class="button-primary">Google로 로그인</button>',
  );
  app.now().signIn?.();
  expect(new URL(app.left[0] ?? "").searchParams.get("client_id")).toMatch(
    /^\d+-[a-z0-9]+\.apps\.googleusercontent\.com$/,
  );
});

test("without a client ID the button cannot be pressed", () => {
  const app = open("", false);
  expect(app.now().signIn).toBeUndefined();
  expect(app.html()).toContain(
    '<button type="button" class="button-primary" disabled>Google로 로그인</button>',
  );
});

test("a phone that cannot keep the state stays, saying sign-in failed", () => {
  const app = open();
  vi.stubGlobal("localStorage", {
    getItem: () => null,
    setItem: () => {
      throw new Error("SecurityError");
    },
    removeItem: () => {},
  });
  app.now().signIn?.();
  expect(app.left).toEqual([]);
  expect(app.html()).toContain("로그인하지 못했습니다.");
});

// The phone after a sign-in that read the account's address.
function remember(email = "one@example.com") {
  kept.set("owlfolio.account", email);
}

test("with a kept address, opening leaves silently, adding no history", () => {
  remember();
  const app = open();
  expect(app.how).toEqual(["replace"]);
  const asked = new URL(app.left[0] ?? "").searchParams;
  expect(asked.get("prompt")).toBe("none");
  expect(asked.get("login_hint")).toBe("one@example.com");
  // Only the name shows while away.
  expect(app.html()).toBe("<main><h1>owlfolio</h1></main>");
});

// Google's answer to the silent request an opening just left with.
function silently(more = "access_token=ya29.new&expires_in=3599"): string {
  const first = open();
  const state = new URL(first.left[0] ?? "").searchParams.get("state");
  return `#state=${state}&${more}`;
}

test("a silent return is signed in, and renews again next time", () => {
  remember();
  const app = open(silently());
  expect(app.now().screen).toBe("find");
  expect(app.hash()).toBe("#/find");
  expect(app.held()?.token).toBe("ya29.new");
  expect(app.left).toEqual([]);
  // The address stays: asked again, a slow Drive could leave none behind.
  expect(abouts()).toEqual([]);
  expect(kept.get("owlfolio.account")).toBe("one@example.com");
  expect(open().how).toEqual(["replace"]);
});

// Google's words for prompt=none, one it has for a tap, and one unknown.
test.each([
  "login_required",
  "interaction_required",
  "consent_required",
  "access_denied",
  "something_new",
])("a silent %s shows the button and does not go round", (error) => {
  remember();
  const hash = silently(`error=${error}`);
  const opened = [open(hash), open(hash), open()];
  for (const app of opened) {
    expect(app.left).toEqual([]);
    expect(app.html()).toContain('<p role="alert">다시 로그인해 주세요.</p>');
    expect(app.html()).toContain("Google로 로그인</button>");
  }
});

test("a silent request never answered is not sent twice", () => {
  // Google's window closed, or a page of Google's that does not come back.
  remember();
  expect(open().left).toHaveLength(1);
  const app = open();
  expect(app.left).toEqual([]);
  app.now().choose("en");
  expect(app.html()).toContain("Please sign in again.");
  // One tap signs in again, and its own cancel is said as before.
  app.now().signIn?.();
  expect(app.how).toEqual(["assign"]);
  expect(open("#error=access_denied").html()).toContain("cancelled");
});

test("offline, opening stays on the start screen", () => {
  remember();
  vi.stubGlobal("navigator", { languages: ["ko-KR"], onLine: false });
  const app = open();
  expect(app.left).toEqual([]);
  expect(app.html()).not.toContain('role="alert"');
});

test("sign out forgets the token and the address, and stays out", () => {
  remember();
  const app = open(silently());
  app.now().signOut();
  expect(app.held()).toBeUndefined();
  expect(app.now().screen).toBe("start");
  expect(app.html()).not.toContain('role="alert"');
  expect(kept.has("owlfolio.account")).toBe(false);
  expect(open().left).toEqual([]);
});

test("an address read late does not come back after sign out", async () => {
  let reply = (_: Response) => {};
  vi.stubGlobal("fetch", () => new Promise((done) => (reply = done)));
  const app = open(answer());
  app.now().signOut();
  reply(Response.json({ user: { emailAddress: "one@example.com" } }));
  await new Promise((done) => setTimeout(done));
  expect(kept.has("owlfolio.account")).toBe(false);
});

const settle = () => new Promise((done) => setTimeout(done));

// Drive names the account, so the sign-in can be renewed.
function named() {
  vi.stubGlobal("fetch", async () =>
    Response.json({ user: { emailAddress: "one@example.com" } }),
  );
}

// Back from a tapped sign-in: the app's page, two of Google's, this answer.
async function returned(start = 1) {
  const { page, hash } = tap(undefined, start);
  const app = open(hash, undefined, start + 3);
  await settle();
  return { page, app };
}

test("after a tapped sign-in the app steps back to where it began", async () => {
  named();
  expect((await returned()).app.gone).toEqual([-3]);
  // A tab that held two other pages first: not back onto those.
  vi.stubGlobal("sessionStorage", storage(new Map()));
  kept.clear();
  expect((await returned(3)).app.gone).toEqual([-3]);
});

test("without the account's address it stays where it is", async () => {
  vi.stubGlobal("fetch", async () => new Response(null, { status: 403 }));
  expect((await returned()).app.gone).toEqual([]);
});

test("not knowing where the app began, it stays and may step later", async () => {
  named();
  const { hash } = tap();
  vi.stubGlobal("sessionStorage", storage(new Map()));
  const app = open(hash, undefined, 4);
  await settle();
  expect(app.gone).toEqual([]);
  kept.delete("owlfolio.account");
  expect((await returned()).app.gone).toEqual([-3]);
});

test("once the person has moved on it stays", async () => {
  named();
  const app = open(answer(), undefined, 4);
  app.now().go("home");
  await settle();
  expect(app.gone).toEqual([]);
});

test("the page stepped back to renews, brought back as it was", async () => {
  named();
  const { page } = await returned();
  // Chrome shows such a page its tab storage as it was: nothing written since.
  vi.stubGlobal("sessionStorage", storage(new Map()));
  page.shown(true);
  expect(page.how).toEqual(["assign", "replace"]);
  expect(page.html()).toBe("<main><h1>owlfolio</h1></main>");
  page.shown(true);
  expect(page.how).toHaveLength(2);
});

test("back from Google's own pages does not renew", () => {
  const { page } = tap();
  remember();
  page.shown(true);
  expect(page.how).toEqual(["assign"]);
});

test("a renewal that fails there is not stepped back to again", async () => {
  named();
  await returned();
  open(silently("error=login_required"));
  expect((await returned()).app.gone).toEqual([]);
});

test("after a renewal that worked, a later sign-in steps back too", async () => {
  named();
  await returned();
  open(silently()).now().signOut();
  expect((await returned()).app.gone).toEqual([-3]);
});

test("with no kept address, opening shows the start screen and stays", () => {
  const app = open();
  expect(app.left).toEqual([]);
  expect(app.html()).toContain("Google로 로그인</button>");
});

const index = async (): Promise<Template[]> =>
  (["KRW", "USD"] as const).map((base) => ({
    lang: "ko",
    base,
    file: `owlfolio-ko-${base}.xlsx`,
    contractVersion: 8,
    commit: "abc123",
  }));

// The sheet the phone remembers, and a search of Drive that gives `found`.
const finds = (found: Found = { state: "none" }) => ({
  id: () => kept.get("owlfolio.sheet"),
  find: vi.fn<NonNullable<SheetFile["find"]>>(async () => found),
});

test("signed in with no sheet, the index's bases are offered", async () => {
  const load = vi.fn(index);
  open("", undefined, 1, load); // not signed in: nothing is read
  expect(load).not.toHaveBeenCalled();
  const app = open(answer(), undefined, 1, load, finds());
  await settle();
  expect(app.html()).toContain('aria-pressed="true"><b aria-hidden="true">₩');
  expect(app.html()).toContain("<small>USD</small>");
});

// A sheet the app knows, answering each read with the next of `answers`.
// `null` for no sheet.
function known(answers: Read[], id: string | null = "sheet-1") {
  const tokens: (string | undefined)[] = [];
  const file: SheetFile = {
    id: () => id ?? undefined,
    open: (_, token) => ({
      read: async () => {
        tokens.push(token());
        return answers.shift() ?? { state: "failed" };
      },
    }),
  };
  return { file, tokens };
}

test("signed in with a sheet, opening reads it with the token", async () => {
  const { file, tokens } = known([{ state: "read", values: {} }]);
  const app = open(answer(), undefined, 1, undefined, file);
  await settle();
  expect(tokens).toEqual(["ya29.secret"]);
  expect(app.now().screen).toBe("home");
  expect(app.now().sheet?.readAt).toEqual(expect.any(Number));
  // Home's link opens the spreadsheet by its file ID.
  expect(app.now().sheet?.url).toBe(
    "https://docs.google.com/spreadsheets/d/sheet-1/edit",
  );
});

test("a read asks for Home's names with the gate", async () => {
  const asked: (readonly string[])[] = [];
  const file: SheetFile = {
    id: () => "sheet-1",
    open: () => ({
      read: async (names) => {
        asked.push(names);
        return { state: "read", values: {} };
      },
    }),
  };
  const app = open(answer(), undefined, 1, undefined, file);
  await settle();
  expect(app.now().screen).toBe("home");
  expect(asked).toEqual([
    [
      ...[...HOME_NAMES, ...GAINS_NAMES, ...FORM_NAMES, ...TRADE_NAMES],
      ...["owl_trade_checks", "owl_trade_check_levels", ...RATE_NAMES],
    ],
  ]);
});

// Seoul's day at the moment of the test, as the sheet's time zone gives it.
const SHEET_ZONE = "Asia/Seoul";

// A read of USD with a live rate and no saved one.
const RATES_READ: Read = {
  state: "read",
  values: {
    owl_base_currency: [["KRW"]],
    owl_currencies: [["KRW"], ["USD"]],
    owl_currency_live: [[null], [1380]],
    owl_saved_rates: [],
    owl_saved_rate_dates: [],
  },
};

// A sheet read as `reads` in turn, whose writer keeps each `rates` call and
// answers the next of `answers`, `rated` once they are used.
// Its `update` keeps each call too, answering the next of `updates`.
function rating(reads: Read[], answers: Rated[] = [], updates: Edited[] = []) {
  const calls: { rows: readonly unknown[]; day: number }[] = [];
  const updated: unknown[][] = [];
  const sheet = known(reads);
  sheet.file.write = () => ({
    save: async () => ({ state: "failed" }),
    find: async () => ({ state: "failed" }),
    edit: async () => ({ state: "failed" }),
    check: async () => ({ state: "failed" }),
    rates: async (rows, day) => {
      calls.push({ rows, day });
      return answers.shift() ?? { state: "rated" };
    },
    update: async (...args) => {
      updated.push(args);
      return updates.shift() ?? { state: "failed" };
    },
  });
  vi.stubGlobal("fetch", async () =>
    Response.json({ properties: { timeZone: SHEET_ZONE } }),
  );
  return { file: sheet.file, calls, updated, tokens: sheet.tokens };
}

const RATES_LINE = "환율을 시트에 저장하지 못했습니다";

test("after a read the rates Google gave are written with the sheet's day, and nothing is said", async () => {
  const sheet = rating([RATES_READ]);
  const app = open(answer(), undefined, 1, undefined, sheet.file);
  await settle();
  expect(sheet.calls).toEqual([
    {
      rows: [{ index: 1, rate: 1380, code: "USD" }],
      day: todayIn(SHEET_ZONE, new Date()),
    },
  ]);
  expect(app.now().sheet?.ratesFailed).toBeUndefined();
  expect(app.html()).not.toContain(RATES_LINE);
});

test("a rate saved today with the same rate is not written by the next read", async () => {
  const day = todayIn(SHEET_ZONE, new Date());
  const saved: Read = {
    state: "read",
    values: {
      ...(RATES_READ.state === "read" && RATES_READ.values),
      owl_saved_rates: [[], [1380, "USD"]],
      owl_saved_rate_dates: [[null], [day]],
    },
  };
  const sheet = rating([RATES_READ, saved]);
  const app = open(answer(), undefined, 1, undefined, sheet.file);
  await settle();
  const clock = later();
  app.now().sheet?.retry();
  await settle();
  clock.mockRestore();
  expect(sheet.calls).toHaveLength(1);
});

test("a write that failed is one quiet line on Home, and goes with the next read that has none", async () => {
  const sheet = rating(
    [RATES_READ, RATES_READ],
    [{ state: "failed", written: true }],
  );
  const app = open(answer(), undefined, 1, undefined, sheet.file);
  await settle();
  // Home still shows; the line is the only mark of it.
  expect(app.now().screen).toBe("home");
  expect(app.now().sheet?.ratesFailed).toBe(true);
  expect(app.html()).toContain(`<p role="status" class="quiet">${RATES_LINE}`);
  const clock = later();
  app.now().sheet?.retry();
  await settle();
  clock.mockRestore();
  expect(sheet.calls).toHaveLength(2);
  expect(app.now().sheet?.ratesFailed).toBeUndefined();
  expect(app.html()).not.toContain(RATES_LINE);
});

test("a sheet of another version leaves the quiet line as it was, neither said nor cleared", async () => {
  const sheet = rating(
    [RATES_READ, RATES_READ],
    [{ state: "failed" }, { state: "other", app: 8 }],
  );
  const app = open(answer(), undefined, 1, undefined, sheet.file);
  await settle();
  expect(app.now().sheet?.ratesFailed).toBe(true);
  const clock = later();
  app.now().sheet?.retry();
  await settle();
  clock.mockRestore();
  expect(sheet.calls).toHaveLength(2);
  expect(app.now().sheet?.ratesFailed).toBe(true);
});

// RATES_READ with the switch's cell: `true`, `false`, or no cell at all.
const withSwitch = (cell: Value | "missing"): Read => ({
  state: "read",
  values: {
    ...(RATES_READ.state === "read" && RATES_READ.values),
    owl_save_rates: cell === "missing" ? "missing" : [[cell]],
  },
});

test("Settings: the switch shows the sheet's value, on without the cell, and none before a read", async () => {
  for (const [cell, shown] of [
    [true, { on: true }],
    [false, { on: false }],
    [null, { on: true }],
    ["missing", { on: true, missing: true }],
  ] as const) {
    const sheet = rating([withSwitch(cell)]);
    const app = open(answer(), undefined, 1, undefined, sheet.file);
    await settle();
    expect(app.now().rates).toMatchObject(shown);
  }
  expect(open(answer()).now().rates).toBeUndefined();
});

test("Settings: with the switch off the next refresh writes no rate, and turning it on writes them", async () => {
  const sheet = rating([withSwitch(false), withSwitch(true)]);
  const app = open(answer(), undefined, 1, undefined, sheet.file);
  await settle();
  expect(sheet.calls).toEqual([]);
  const clock = later();
  app.now().sheet?.retry();
  await settle();
  clock.mockRestore();
  expect(sheet.calls).toHaveLength(1);
});

test("Settings: turning it off writes the cell given what was read, then reads the sheet again", async () => {
  const sheet = rating(
    [withSwitch(true), withSwitch(false)],
    [],
    [{ state: "edited", index: 0, row: [false], differs: [] }],
  );
  const app = open(answer(), undefined, 1, undefined, sheet.file);
  await settle();
  app.now().rates?.set(false);
  await settle();
  expect(sheet.updated).toEqual([["owl_save_rates", 0, [true], [false]]]);
  // The opening's read, and the read after the write.
  expect(sheet.tokens).toHaveLength(2);
  expect(app.now().rates).toMatchObject({ on: false });
  expect(app.now().rates?.said).toBeUndefined();
  // Nothing about it is kept on the phone.
  expect([...kept.keys()].filter((key) => /rate|switch/i.test(key))).toEqual(
    [],
  );
});

test("Settings: a cell changed since the read, or a failed write, shows the sheet's value and one sentence", async () => {
  const sheet = rating(
    [withSwitch(true), withSwitch(false), withSwitch(true)],
    [],
    [
      { state: "changed", rows: [{ index: 0, cells: [false] }] },
      { state: "failed" },
    ],
  );
  const app = open(answer(), undefined, 1, undefined, sheet.file);
  await settle();
  app.now().rates?.set(false);
  await settle();
  // The person had already turned it off in the sheet.
  expect(app.now().rates).toMatchObject({ on: false, said: "changed" });
  app.now().rates?.set(true);
  await settle();
  expect(app.now().rates).toMatchObject({ on: true, said: "failed" });
  // Signing out forgets the sentence with the rest.
  app.now().signOut();
  expect(app.now().rates).toBeUndefined();
});

test("Settings: the sentence waits for the sheet's value, a second press meanwhile does nothing, and a later read clears it", async () => {
  const sheet = rating(
    [withSwitch(true), withSwitch(false), withSwitch(false)],
    [],
    [{ state: "changed", rows: [{ index: 0, cells: [false] }] }],
  );
  // The write is held until the test lets it go.
  let release = () => {};
  const held = new Promise<void>((done) => {
    release = done;
  });
  const write = sheet.file.write;
  if (!write) throw new Error("the sheet has a writer");
  sheet.file.write = (...args) => {
    const made = write(...args);
    const update = made.update;
    return {
      ...made,
      update: async (...asked) => {
        await held;
        return update ? update(...asked) : { state: "failed" };
      },
    };
  };
  const app = open(answer(), undefined, 1, undefined, sheet.file);
  await settle();
  app.now().rates?.set(false);
  app.now().rates?.set(false);
  await settle();
  // Nothing has come back: no sentence, the switch as it was.
  expect(app.now().rates).toMatchObject({ on: true });
  expect(app.now().rates?.said).toBeUndefined();
  release();
  await settle();
  // One write only, and the sentence beside the value the read gave.
  expect(sheet.updated).toHaveLength(1);
  expect(app.now().rates).toMatchObject({ on: false, said: "changed" });
  // The next refresh shows the sheet's value alone.
  const clock = later();
  app.now().sheet?.retry();
  await settle();
  clock.mockRestore();
  expect(app.now().rates?.said).toBeUndefined();
});

test("Settings: after turning it off the next refresh writes no rate", async () => {
  const sheet = rating(
    [withSwitch(true), withSwitch(false), withSwitch(false)],
    [],
    [{ state: "edited", index: 0, row: [false], differs: [] }],
  );
  const app = open(answer(), undefined, 1, undefined, sheet.file);
  await settle();
  // The opening's read, with the switch on, wrote the rates.
  expect(sheet.calls).toHaveLength(1);
  app.now().rates?.set(false);
  await settle();
  const clock = later();
  app.now().sheet?.retry();
  await settle();
  clock.mockRestore();
  expect(app.now().rates).toMatchObject({ on: false });
  expect(sheet.calls).toHaveLength(1);
});

test("Settings: without the switch's name nothing is written", async () => {
  const sheet = rating([withSwitch("missing")]);
  const app = open(answer(), undefined, 1, undefined, sheet.file);
  await settle();
  app.now().rates?.set(false);
  await settle();
  expect(sheet.updated).toEqual([]);
  expect(app.now().rates).toMatchObject({ on: true, missing: true });
});

test("a running save is no failure to say", async () => {
  const sheet = rating([RATES_READ], [{ state: "saving" }]);
  const app = open(answer(), undefined, 1, undefined, sheet.file);
  await settle();
  expect(sheet.calls).toHaveLength(1);
  expect(app.now().sheet?.ratesFailed).toBeUndefined();
});

test("the open sheet's save writes with the token and reads the row's check", async () => {
  const { file, tokens } = known([
    { state: "read", values: {} },
    { state: "read", values: { owl_trade_checks: [["a note"]] } },
  ]);
  const writes: unknown[] = [];
  file.write = (_, token) => ({
    save: async (row) => {
      writes.push([token(), row]);
      return { state: "saved", id: "tAAAAAAA1", index: 0, retries: 0 };
    },
    find: async () => ({ state: "failed" }),
    edit: async () => ({ state: "failed" }),
    check: async () => ({ state: "failed" }),
  });
  const app = open(answer(), undefined, 1, undefined, file);
  await settle();
  const done = await app.now().sheet?.save?.([46000, "Buy"]);
  expect(writes).toEqual([["ya29.secret", [46000, "Buy"]]]);
  // Opening's read, the row's check, and the read every save makes.
  expect(tokens).toEqual(["ya29.secret", "ya29.secret", "ya29.secret"]);
  expect(done).toEqual({
    state: "saved",
    id: "tAAAAAAA1",
    said: { text: "a note", level: "plain" },
  });
  // Signed out, the sheet's writer goes with its reading.
  app.now().signOut();
  expect(app.now().sheet?.save).toBeUndefined();
});

test("a typed price is written with the sheet's today, then the sheet is read again", async () => {
  const zone = "Pacific/Kiritimati";
  vi.stubGlobal("fetch", async () =>
    Response.json({ properties: { timeZone: zone } }),
  );
  const settings = [["AAPL", null, "주식", 0.1, 180]];
  const { file, tokens } = known([
    { state: "read", values: { owl_ticker_settings: settings } },
    { state: "read", values: {} },
  ]);
  const asked: unknown[] = [];
  file.write = () => ({
    save: async () => ({ state: "failed" }),
    find: async () => ({ state: "failed" }),
    edit: async () => ({ state: "failed" }),
    check: async () => ({ state: "failed" }),
    price: async (...args) => {
      asked.push(args);
      return { state: "priced", index: 0, differs: [] };
    },
  });
  const app = open(answer(), undefined, 1, undefined, file);
  await settle();
  expect(await app.now().sheet?.price?.("AAPL", 200)).toEqual({
    state: "saved",
  });
  const day = todayIn(zone, new Date());
  expect(asked).toEqual([["AAPL", { row: settings[0] }, 200, day]]);
  // Opening's read, and the read after the save.
  expect(tokens).toHaveLength(2);
  app.now().signOut();
  expect(app.now().sheet?.price).toBeUndefined();
});

test("with no writer of typed prices, Home is given no price save", async () => {
  const { file } = known([{ state: "read", values: {} }]);
  file.write = () => ({
    save: async () => ({ state: "failed" }),
    find: async () => ({ state: "failed" }),
    edit: async () => ({ state: "failed" }),
    check: async () => ({ state: "failed" }),
  });
  const app = open(answer(), undefined, 1, undefined, file);
  await settle();
  expect(app.now().sheet).toBeDefined();
  expect(app.now().sheet?.price).toBeUndefined();
});

// A sheet read at once, `read` each time, whose writer gives trades typed by
// hand their IDs as `ided` answers, counting reads and calls (#170).
function typedByHand(
  ided: () => Promise<Ided>,
  read: Read | (() => Read) = { state: "read", values: {} },
) {
  const calls = { reads: 0, fills: 0 };
  const file: SheetFile = {
    id: () => "sheet-1",
    open: () => ({
      read: async () => {
        calls.reads += 1;
        return typeof read === "function" ? read() : read;
      },
    }),
    write: () => ({
      save: async () => ({ state: "failed" }),
      find: async () => ({ state: "failed" }),
      edit: async () => ({ state: "failed" }),
      check: async () => ({ state: "failed" }),
      fillIds: async () => {
        calls.fills += 1;
        return ided();
      },
    }),
  };
  return { file, calls };
}

const ided = (given: Given[], moved: Given[] = []): Ided => ({
  state: "ided",
  given,
  taken: [],
  moved,
  formulas: [],
});

// The next pull reads: the last read started longer ago than a refresh lasts.
function later(pulls = 1) {
  const at = performance.now() + pulls * MERGE_MS;
  return vi.spyOn(performance, "now").mockReturnValue(at);
}

test("an opening gives typed trades their IDs once, then reads again", async () => {
  const sheet = typedByHand(async () => ided([{ index: 0, id: "tA1" }]));
  const app = open(answer(), undefined, 1, undefined, sheet.file);
  await settle();
  expect(sheet.calls).toEqual({ reads: 2, fills: 1 });
  const clock = later();
  app.now().sheet?.retry();
  await settle();
  clock.mockRestore();
  expect(sheet.calls).toEqual({ reads: 3, fills: 1 });
});

// A trade typed in the sheet, as a read gives it.
const typedRow = (id: string | null, amount: number): Value[] => [
  ...[46000, null, null, id, "매수", "AAPL", "USD", 1, amount],
];

test("a trade typed after the opening gets its ID on the next read, once", async () => {
  let rows = [typedRow("tA1", 1)];
  const sheet = typedByHand(
    async () => {
      const index = rows.findIndex((row) => row[3] === null);
      if (index < 0) return ided([]);
      rows = [typedRow("tA1", 1), typedRow("tA2", 2)];
      return ided([{ index, id: "tA2" }]);
    },
    () => ({ state: "read", values: { owl_trades: rows } }),
  );
  const app = open(answer(), undefined, 1, undefined, sheet.file);
  await settle();
  expect(sheet.calls).toEqual({ reads: 1, fills: 1 });
  rows = [...rows, typedRow(null, 2)];
  const clock = later();
  app.now().sheet?.retry();
  await settle();
  clock.mockRestore();
  // The pull's read, and one after the ID so the screens hold it.
  expect(sheet.calls).toEqual({ reads: 3, fills: 2 });
});

test("a trade left without an ID is tried again only once it changes", async () => {
  let rows = [typedRow(null, 1)];
  const sheet = typedByHand(
    async () => ided([]),
    () => ({ state: "read", values: { owl_trades: rows } }),
  );
  const app = open(answer(), undefined, 1, undefined, sheet.file);
  await settle();
  const pull = async (nth: number) => {
    const clock = later(nth);
    app.now().sheet?.retry();
    await settle();
    clock.mockRestore();
  };
  await pull(1);
  expect(sheet.calls).toEqual({ reads: 2, fills: 1 });
  rows = [typedRow(null, 2)];
  await pull(2);
  expect(sheet.calls).toEqual({ reads: 3, fills: 2 });
});

test("an ID landing off its row is written too: the sheet is read again", async () => {
  const sheet = typedByHand(async () => ided([], [{ index: 0, id: "tA1" }]));
  open(answer(), undefined, 1, undefined, sheet.file);
  await settle();
  expect(sheet.calls).toEqual({ reads: 2, fills: 1 });
});

test("with no ID written, the opening's read is the only one", async () => {
  const sheet = typedByHand(async () => ided([]));
  open(answer(), undefined, 1, undefined, sheet.file);
  await settle();
  expect(sheet.calls).toEqual({ reads: 1, fills: 1 });
});

test("a sheet of another version is given no ID", async () => {
  const sheet = typedByHand(async () => ided([]), {
    state: "other",
    sheet: 3,
    app: 8,
  });
  open(answer(), undefined, 1, undefined, sheet.file);
  await settle();
  expect(sheet.calls.fills).toBe(0);
});

test.each(["busy", "saving"] as const)(
  "IDs not given for %s are tried again on the next read",
  async (trouble) => {
    const answers: Ided[] = [{ state: trouble }, ided([])];
    const sheet = typedByHand(async () => answers.shift() ?? ided([]));
    const app = open(answer(), undefined, 1, undefined, sheet.file);
    await settle();
    expect(sheet.calls).toEqual({ reads: 1, fills: 1 });
    const clock = later();
    app.now().sheet?.retry();
    await settle();
    app.now().sheet?.retry();
    await settle();
    clock.mockRestore();
    expect(sheet.calls.fills).toBe(2);
  },
);

test("IDs sent before trouble are read for once a later try ends", async () => {
  const answers: Ided[] = [{ state: "failed", written: true }, ided([])];
  const sheet = typedByHand(async () => answers.shift() ?? ided([]));
  const app = open(answer(), undefined, 1, undefined, sheet.file);
  await settle();
  const clock = later();
  app.now().sheet?.retry();
  await settle();
  clock.mockRestore();
  // The opening's read, the pull's, and one for IDs that may have landed.
  expect(sheet.calls).toEqual({ reads: 3, fills: 2 });
});

// Two trades sharing an ID, as a copied row leaves (#171).
const COPIED: Read = {
  state: "read",
  values: {
    owl_trades: [
      [46000, null, "ISA", "tAAAAAAA1", "매수", "005930", null, 1],
      [46000, null, "ISA", "tAAAAAAA1", "매수", "005930", null, 1],
    ],
  },
};

// A sheet read at once, `read` each time, with no ID to fill, whose writer
// splits shared IDs as `split` answers, keeping what each call was given.
function copied(split: () => Promise<Split>, read: Read = COPIED) {
  const calls = { reads: 0, splits: [] as unknown[] };
  const file: SheetFile = {
    id: () => "sheet-1",
    open: () => ({
      read: async () => {
        calls.reads += 1;
        return read;
      },
    }),
    write: () => ({
      save: async () => ({ state: "failed" }),
      find: async () => ({ state: "failed" }),
      edit: async () => ({ state: "failed" }),
      check: async () => ({ state: "failed" }),
      fillIds: async () => ided([]),
      splitIds: async (shown) => {
        calls.splits.push(shown);
        return split();
      },
    }),
  };
  return { file, calls };
}

const split = (given: Given[], changed: number[] = []): Split => ({
  state: "split",
  given,
  changed,
  moved: [],
  outside: [],
  formulas: [],
  first: 5,
});

test("a read showing a shared ID splits it with the trades read, then reads again", async () => {
  // Written each time, three at most: a split repeated per read would end.
  let tries = 0;
  const sheet = copied(async () =>
    tries++ < 3 ? split([{ index: 1, id: "tB" }]) : split([]),
  );
  open(answer(), undefined, 1, undefined, sheet.file);
  await settle();
  const trades = (COPIED.state === "read" && COPIED.values.owl_trades) || [];
  // The read after the split shows the same rows here: it splits no more.
  expect(sheet.calls).toEqual({ reads: 2, splits: [trades] });
});

test("a copy the split cannot give a new ID is shown with its sheet row", async () => {
  // Row 1 of the block, which starts on the sheet's row 5, is below it.
  const sheet = copied(async () => ({ ...split([]), outside: [1] }));
  const app = open(answer(), undefined, 1, undefined, sheet.file);
  await settle();
  expect(app.now().sheet?.unsplit).toEqual([
    { index: 1, id: "TAAAAAAA1", row: 6 },
  ]);
});

test("nothing written, or no ID shared, reads nothing more", async () => {
  const unchanged = copied(async () => split([], [1]));
  open(answer(), undefined, 1, undefined, unchanged.file);
  await settle();
  expect(unchanged.calls.reads).toBe(1);
  expect(unchanged.calls.splits).toHaveLength(1);
  const apart: Read = { state: "read", values: { owl_trades: [] } };
  const none = copied(async () => split([]), apart);
  open(answer(), undefined, 1, undefined, none.file);
  await settle();
  expect(none.calls.splits).toEqual([]);
});

test("a shared ID left for a running save is split on the next read", async () => {
  const answers: Split[] = [{ state: "saving" }, split([])];
  const sheet = copied(async () => answers.shift() ?? split([]));
  const app = open(answer(), undefined, 1, undefined, sheet.file);
  await settle();
  expect(sheet.calls.splits).toHaveLength(1);
  const clock = later();
  app.now().sheet?.retry();
  await settle();
  clock.mockRestore();
  expect(sheet.calls.splits).toHaveLength(2);
});

test("rows that split to nothing are not tried again until they change", async () => {
  const sheet = copied(async () => split([], [1]));
  const app = open(answer(), undefined, 1, undefined, sheet.file);
  await settle();
  const clock = later();
  app.now().sheet?.retry();
  await settle();
  clock.mockRestore();
  // Two reads of the same rows: one split, and the writer's lock left free.
  expect(sheet.calls.reads).toBe(2);
  expect(sheet.calls.splits).toHaveLength(1);
});

test("trouble after the new IDs were sent reads again, as they may have landed", async () => {
  const sheet = copied(async () =>
    sheet.calls.splits.length === 1
      ? { state: "failed", written: true }
      : split([]),
  );
  open(answer(), undefined, 1, undefined, sheet.file);
  await settle();
  expect(sheet.calls).toMatchObject({ reads: 2 });
  expect(sheet.calls.splits).toHaveLength(1);
});

test("once typed trades are given IDs, the read after them splits", async () => {
  const sheet = copied(async () => split([]));
  const write = sheet.file.write;
  let fills = 0;
  sheet.file.write = (id, token) => ({
    ...(write?.(id, token) as ReturnType<NonNullable<typeof write>>),
    fillIds: async () => {
      fills += 1;
      // While the IDs are given, the opening's read splits nothing.
      expect(sheet.calls.splits).toEqual([]);
      return ided([{ index: 0, id: "tA1" }]);
    },
  });
  open(answer(), undefined, 1, undefined, sheet.file);
  await settle();
  expect(fills).toBe(1);
  expect(sheet.calls).toMatchObject({ reads: 2 });
  expect(sheet.calls.splits).toHaveLength(1);
});

test("a sheet of another version gets no split", async () => {
  const sheet = copied(async () => split([]), {
    state: "other",
    sheet: 3,
    app: 8,
  });
  open(answer(), undefined, 1, undefined, sheet.file);
  await settle();
  expect(sheet.calls.splits).toEqual([]);
});

// A sheet whose reads after opening wait to be answered, and whose save is
// saved at row 0 of the block; the check after a save answers `check`.
function saving(
  writer?: SheetFile["write"],
  check: (ids: readonly string[]) => Promise<Checked> = async () => ({
    state: "failed",
  }),
  first: Read = { state: "read", values: {} },
) {
  const waiting: ((read: Read) => void)[] = [];
  let reads = 0;
  const file: SheetFile = {
    id: () => "sheet-1",
    open: () => ({
      read: () => {
        reads += 1;
        if (reads === 1) return Promise.resolve(first);
        return new Promise<Read>((answer) => waiting.push(answer));
      },
    }),
    write:
      writer ??
      (() => ({
        save: async () => ({ state: "saved", id: "tA1", index: 0, retries: 0 }),
        find: async () => ({ state: "failed" }),
        edit: async () => ({ state: "failed" }),
        check,
      })),
  };
  // Answers the oldest read still waiting.
  const answer = async (read: Read) => {
    await until(() => waiting.length > 0);
    waiting.shift()?.(read);
    await settle();
  };
  return { file, answer };
}

const AFTER: Read = { state: "read", values: { owl_after: [["saved"]] } };

test.each(["home", "trades"] as const)(
  "a save with nothing to say reads the sheet, then returns to %s, saying saved",
  async (from) => {
    const sheet = saving();
    const app = open(answer(), undefined, 1, undefined, sheet.file);
    await settle();
    app.now().go(from);
    app.now().go("add");
    const done = app.now().sheet?.save?.([46000, "Buy"]);
    await sheet.answer({ state: "read", values: {} }); // the row's check
    // Still on the form until the read the save makes has ended.
    expect(app.gone).toEqual([]);
    await sheet.answer(AFTER);
    expect(await done).toEqual({ state: "saved", id: "tA1" });
    expect(app.gone).toEqual([-1]);
    app.stepBack();
    expect(app.now().screen).toBe(from);
    expect(app.now().sheet?.values).toEqual(AFTER.values);
    expect(app.now().saved).toBe(true);
    // Said on that screen only: gone on the next.
    app.now().go("settings");
    expect(app.now().saved).toBeUndefined();
  },
);

test.each([
  ["the sheet's sentence", { values: { owl_trade_checks: [["Too much"]] } }],
  ["no check read", { state: "failed" }],
] as const)(
  "a save with %s stays on the form, the sheet read again",
  async (_, check) => {
    const sheet = saving();
    const app = open(answer(), undefined, 1, undefined, sheet.file);
    await settle();
    app.now().go("add");
    const done = app.now().sheet?.save?.([46000, "Buy"]);
    await sheet.answer({ state: "read", ...check } as Read);
    // Said at once: the form does not wait for the read the save makes.
    expect((await done)?.state).toBe("saved");
    await sheet.answer(AFTER);
    expect(app.gone).toEqual([]);
    expect(app.now().screen).toBe("add");
    expect(app.now().sheet?.values).toEqual(AFTER.values);
    expect(app.now().saved).toBeUndefined();
  },
);

test("a retry that keeps the first values reads the sheet, and stays on the form", async () => {
  // The retry finds its first write with other values, and the change to
  // the form's is refused: that row still shows something else.
  const sheet = saving(() => ({
    save: async () => ({ state: "found", id: "tA1", index: 0 }),
    find: async () => ({ state: "found", rows: [{ index: 0, cells: [1] }] }),
    edit: async () => ({ state: "changed", rows: [] }),
    check: async () => ({ state: "failed" }),
  }));
  const app = open(answer(), undefined, 1, undefined, sheet.file);
  await settle();
  app.now().go("add");
  const done = await app.now().sheet?.save?.([2], "tA1");
  expect(done).toEqual({ state: "kept", id: "tA1" });
  await sheet.answer(AFTER);
  expect(app.now().sheet?.values).toEqual(AFTER.values);
  expect(app.now().screen).toBe("add");
  expect(app.gone).toEqual([]);
});

test("a saved trade a later read lacks is asked about on every screen; yes adds it, no forgets it", async () => {
  let clock = 0;
  vi.spyOn(Date, "now").mockImplementation(() => (clock += 1));
  const sheet = saving();
  const app = open(answer(), undefined, 1, undefined, sheet.file);
  await settle();
  app.now().go("add");
  const trade = [46000, null, null, null, "Buy"];
  const done = app.now().sheet?.save?.(trade);
  await sheet.answer({ state: "read", values: {} }); // the row's check
  // The read the save makes holds no row with its ID.
  await sheet.answer({ state: "read", values: { owl_trades: [] } });
  expect((await done)?.state).toBe("saved");
  app.stepBack();
  expect(app.now().sheet?.missing?.list()).toMatchObject([{ cells: trade }]);
  expect(app.html()).toContain("저장했던 이 거래가 시트에 없습니다.");
  app.now().go("settings");
  expect(app.html()).toContain("다시 추가할까요?");
  // Yes saves it anew, and reads.
  const [{ key = "" } = {}] = app.now().sheet?.missing?.list() ?? [];
  app.now().sheet?.missing?.add(key);
  await sheet.answer({ state: "read", values: {} }); // the row's check
  expect(app.html()).toContain("다시 추가했습니다.");
  await sheet.answer({ state: "read", values: { owl_trades: [] } });
  // Said until the screen changes; that read lacks it again, and asks again.
  app.now().go("trades");
  expect(app.now().screen).toBe("trades");
  const [again, ...more] = app.now().sheet?.missing?.list() ?? [];
  expect(again).toEqual({ key: again?.key, id: "tA1", cells: trade });
  expect(more).toEqual([]);
  // No writes nothing and forgets it, on the phone too.
  app.now().sheet?.missing?.drop(again?.key ?? "");
  expect(app.now().sheet?.missing).toBeUndefined();
  expect(JSON.parse(kept.get("owlfolio.unsaved") ?? "")).toEqual([]);
  vi.restoreAllMocks();
});

test("the check a few seconds after a save asks about it, and the screen no longer says it saved", async () => {
  let clock = 0;
  vi.spyOn(Date, "now").mockImplementation(() => (clock += 1));
  // The check after a save waits here until the test runs it.
  const later: (() => void)[] = [];
  const timer = setTimeout;
  vi.stubGlobal("setTimeout", (run: () => void, ms?: number) =>
    ms === CHECK_MS ? later.push(run) : timer(run, ms),
  );
  const asked: (readonly string[])[] = [];
  const sheet = saving(undefined, async (ids) => {
    asked.push(ids);
    return { state: "checked", missing: [...ids] };
  });
  const app = open(answer(), undefined, 1, undefined, sheet.file);
  await settle();
  app.now().go("add");
  const done = app.now().sheet?.save?.([46000, null, null, null, "Buy"]);
  await sheet.answer({ state: "read", values: {} }); // the row's check
  // The read the save makes holds the trade: nothing is asked.
  const held = [[46000, null, null, "tA1", "Buy"]];
  await sheet.answer({ state: "read", values: { owl_trades: held } });
  expect((await done)?.state).toBe("saved");
  app.stepBack();
  expect(app.now().saved).toBe(true);
  expect(app.now().sheet?.missing).toBeUndefined();
  // Five seconds on, the sheet no longer holds it.
  clock += CHECK_MS;
  later.shift()?.();
  await settle();
  expect(asked).toEqual([["tA1"]]);
  expect(app.now().sheet?.missing?.list()).toMatchObject([{ id: "tA1" }]);
  expect(app.now().saved).toBeUndefined();
  expect(app.html()).toContain("저장했던 이 거래가 시트에 없습니다.");
  expect(app.html()).not.toContain("저장했습니다.");
  vi.restoreAllMocks();
});

test.each(["home", "trades"] as const)(
  "keeping a trade the sheet spoke of returns to %s, saying saved",
  async (from) => {
    const sheet = saving();
    const app = open(answer(), undefined, 1, undefined, sheet.file);
    await settle();
    app.now().go(from);
    app.now().go("add");
    // A quick second tap, before the step back lands, takes no second step.
    const keep = app.now().sheet?.keep;
    keep?.();
    keep?.();
    expect(app.gone).toEqual([-1]);
    app.stepBack();
    expect(app.now().screen).toBe(from);
    expect(app.now().saved).toBe(true);
  },
);

test("back off a form with unsaved input asks; staying keeps it, discarding returns to Home unsaid", async () => {
  const sheet = saving();
  const app = open(answer(), undefined, 1, undefined, sheet.file);
  await settle();
  app.now().go("add");
  app.now().sheet?.unsaved?.(true);
  // The person's back is undone by a step forward, and then asked.
  app.stepBack();
  expect(app.gone).toEqual([1]);
  expect(app.now().sheet?.asking).toBeUndefined();
  app.stepForward();
  expect(app.now().screen).toBe("add");
  app.now().sheet?.asking?.stay();
  expect(app.now().sheet?.asking).toBeUndefined();
  app.stepBack();
  app.stepForward();
  // A quick second tap, before the step back lands, takes no second step.
  const leave = app.now().sheet?.asking?.leave;
  leave?.();
  leave?.();
  expect(app.gone).toEqual([1, 1, -1]);
  app.stepBack();
  expect(app.now().screen).toBe("home");
  expect(app.now().saved).toBeUndefined();
});

// One trade in the sheet, and an edit of its amount.
const TRADE: Value[] = [
  ...[46037, 3, null, "tA1", "Buy", "AAPL"],
  ...["USD", 2, 1000, null, null, null],
];
const EDIT = {
  id: "tA1",
  shown: TRADE,
  next: TRADE.with(8, 3000),
  tried: [],
};
const TRADES: Read = { state: "read", values: { owl_trades: [TRADE] } };

// The app on that trade, opened from Trades; its edit and its delete answer
// `edited`.
async function editingWith(edited: Edited, read = TRADES, formulas?: number[]) {
  const check = async (): Promise<Checked> => ({ state: "failed" });
  const writer: SheetFile["write"] = () => ({
    save: async () => ({ state: "failed" }),
    find: async () => ({ state: "failed" }),
    edit: async () => edited,
    empty: async () => edited,
    check,
    ...(formulas && { fillIds: async () => ({ ...ided([]), formulas }) }),
  });
  const { file, answer: reads } = saving(writer, check, read);
  const app = open(answer(), undefined, 1, undefined, file);
  await settle();
  app.now().go("trades");
  app.now().sheet?.open?.(0);
  return { app, reads };
}

test("a trade opens with its row's check message, read-only when its ID is a formula", async () => {
  const values = {
    owl_trades: [TRADE],
    owl_trade_checks: [["too many"]],
    owl_trade_check_levels: [[1]],
  };
  const read: Read = { state: "read", values };
  const { app } = await editingWith({ state: "gone" }, read, []);
  const said = '<p role="alert" class="problem">too many</p>';
  expect(app.html()).toContain(said);
  expect(app.html()).toContain('value="1000"');
  const formula = await editingWith({ state: "gone" }, read, [0]);
  expect(formula.app.html()).toContain("ID 칸에 수식이 있어");
  expect(formula.app.html()).toContain(said);
});

test("a trade opened from Trades and saved returns there, saying saved", async () => {
  // Saved as new a moment ago, so still watched; and input kept before.
  const watched = { key: "k", sheet: "sheet-1", id: "tA1", cells: [] };
  const list = [{ ...watched, at: Date.now() }];
  kept.set("owlfolio.unsaved", JSON.stringify(list));
  kept.set("owlfolio.draft", "{}");
  const { app, reads } = await editingWith({
    state: "edited",
    index: 0,
    row: EDIT.next,
    differs: [],
  });
  expect(app.now().screen).toBe("edit");
  expect(app.html()).toContain("<h1>거래 고치기</h1>");
  expect(app.now().sheet?.edit?.start.opened.cells).toEqual(TRADE);
  const done = app.now().sheet?.edit?.save(EDIT);
  await reads({ state: "read", values: {} }); // the row's check
  expect(app.gone).toEqual([]);
  await reads(AFTER);
  expect((await done)?.state).toBe("saved");
  expect(kept.get("owlfolio.unsaved")).toContain("3000");
  expect(kept.has("owlfolio.draft")).toBe(false);
  expect(app.gone).toEqual([-1]);
  app.stepBack();
  expect(app.now().screen).toBe("trades");
  expect(app.now().saved).toBe(true);
  // "Forward" opens no form on the old cells: stepped back off.
  app.stepForward();
  expect(app.now().screen).toBe("trades");
  expect(app.gone).toEqual([-1, -1]);
});

test.each([
  ["changed in the sheet", { state: "gone" }, true],
  ["perhaps landed", { state: "failed", written: true }, true],
  ["not sent", { state: "failed" }, false],
] as const)(
  "an edit %s stays on the form; the sheet is read if it may differ",
  async (_, edited, read) => {
    const { app, reads } = await editingWith(edited);
    const done = await app.now().sheet?.edit?.save(EDIT);
    expect(done?.state).toBe(
      read && edited.state === "gone" ? "gone" : "again",
    );
    if (read) await reads(AFTER);
    const shows = read ? AFTER : TRADES;
    expect(app.now().sheet?.values).toEqual(
      shows.state === "read" && shows.values,
    );
    expect(app.now().screen).toBe("edit");
    expect(app.gone).toEqual([]);
  },
);

const DELETION = { id: "tA1", shown: TRADE };

test("a deleted trade returns to Trades once the sheet is read, and is not asked about", async () => {
  // Saved as new a moment ago, so still watched; and input kept before.
  const watched = { key: "k", sheet: "sheet-1", id: "tA1", cells: [] };
  const list = [{ ...watched, at: Date.now() }];
  kept.set("owlfolio.unsaved", JSON.stringify(list));
  kept.set("owlfolio.draft", "{}");
  const blank = Array<Value>(12).fill(null);
  const { app, reads } = await editingWith({
    state: "edited",
    index: 0,
    row: blank,
    differs: [],
  });
  const done = app.now().sheet?.edit?.remove?.(DELETION);
  await settle();
  // Still on the form until that read has ended.
  expect(app.gone).toEqual([]);
  await reads({ state: "read", values: { owl_trades: [blank] } });
  expect(await done).toEqual({ state: "deleted" });
  expect(app.gone).toEqual([-1]);
  app.stepBack();
  expect(app.now().screen).toBe("trades");
  expect(app.now().sheet?.values?.owl_trades).toEqual([blank]);
  expect(app.now().sheet?.missing).toBeUndefined();
  expect(kept.get("owlfolio.unsaved")).toBe("[]");
  expect(kept.has("owlfolio.draft")).toBe(false);
  // Said as deleted, not as saved, and on that screen only.
  expect(app.html()).toContain(
    '<h1>거래</h1><p role="status" class="saved">삭제했습니다.</p>',
  );
  expect(app.now().saved).toBeUndefined();
  app.now().go("settings");
  expect(app.now().deleted).toBeUndefined();
});

test.each([
  ["already gone", { state: "gone" }, "gone", true],
  ["perhaps landed", { state: "failed", written: true }, "again", true],
  ["not sent", { state: "failed" }, "again", false],
] as const)(
  "a delete %s stays on the form; the sheet is read if it may differ",
  async (_, emptied, state, read) => {
    const watched = { key: "k", sheet: "sheet-1", id: "tA1", cells: [] };
    const list = [{ ...watched, at: Date.now() }];
    kept.set("owlfolio.unsaved", JSON.stringify(list));
    const { app, reads } = await editingWith(emptied);
    const done = await app.now().sheet?.edit?.remove?.(DELETION);
    expect(done?.state).toBe(state);
    if (read) await reads(AFTER);
    // Never offered back while the form says to try the delete again.
    expect(app.now().sheet?.missing).toBeUndefined();
    expect(kept.get("owlfolio.unsaved") === "[]").toBe(read);
    const shows = read ? AFTER : TRADES;
    expect(app.now().sheet?.values).toEqual(
      shows.state === "read" && shows.values,
    );
    expect(app.now().screen).toBe("edit");
    expect(app.gone).toEqual([]);
  },
);

test("another trade perhaps erased is told on the screen left for, until the next", async () => {
  const moved = { state: "moved", row: 12, written: true } as const;
  const told =
    '<p role="alert" class="saved">삭제하는 사이 시트가 바뀌어 다른 거래가 지워졌을 수 있습니다. 버전 기록에서 입력 시트 12행을 확인해 주세요.</p>';
  const { app } = await editingWith(moved);
  const done = app.now().sheet?.edit?.remove?.(DELETION);
  app.stepBack();
  await done;
  expect(app.now().screen).toBe("trades");
  expect(app.html()).toContain(`<h1>거래</h1>${told}`);
  app.now().go("settings");
  expect(app.html()).not.toContain("12행");
  // Another trade opened meanwhile is not the form that deleted.
  const other = (await editingWith(moved)).app;
  const late = other.now().sheet?.edit?.remove?.(DELETION);
  other.stepBack();
  other.now().sheet?.open?.(0);
  await late;
  expect(other.html()).toContain(`<h1>거래 고치기</h1>${told}`);
  // Still on its form, the form says it, once.
  const stays = (await editingWith(moved)).app;
  await stays.now().sheet?.edit?.remove?.(DELETION);
  expect(stays.html()).not.toContain("12행");
});

test("a save whose form was left before its answer moves no screen", async () => {
  const sheet = saving();
  const app = open(answer(), undefined, 1, undefined, sheet.file);
  await settle();
  app.now().go("add");
  const done = app.now().sheet?.save?.([46000, "Buy"]);
  app.now().go("trades");
  await sheet.answer({ state: "read", values: {} });
  await sheet.answer(AFTER);
  await done;
  expect(app.now().screen).toBe("trades");
  expect(app.now().saved).toBeUndefined();
});

test("a form opened again during a save's read is not closed by it", async () => {
  const sheet = saving();
  const app = open(answer(), undefined, 1, undefined, sheet.file);
  await settle();
  app.now().go("add");
  const done = app.now().sheet?.save?.([46000, "Buy"]);
  await sheet.answer({ state: "read", values: {} });
  app.stepBack();
  app.now().go("add");
  await sheet.answer(AFTER);
  await done;
  expect(app.gone).toEqual([]);
  expect(app.now().screen).toBe("add");
});

test("with no sheet, or signed out, nothing is read", async () => {
  const none = known([], null);
  open(answer(), undefined, 1, undefined, none.file);
  const out = known([]);
  open("", undefined, 1, undefined, out.file);
  await settle();
  expect([...none.tokens, ...out.tokens]).toEqual([]);
});

test.each([
  [9, "이 시트는 버전 9이고, 이 앱은 버전 8을 읽습니다."],
  [undefined, "이 시트에는 owlfolio 버전이 없습니다."],
])(
  "a sheet of version %s shows the version screen",
  async (sheet, sentence) => {
    const { file } = known([
      { state: "other", ...(sheet !== undefined && { sheet }), app: 8 },
    ]);
    const app = open(answer(), undefined, 1, undefined, file);
    await settle();
    expect(app.now().screen).toBe("version");
    expect(app.html()).toContain(sentence);
  },
);

test("a failed read says why on the screen; coming back reads again", async () => {
  const { file, tokens } = known([
    { state: "busy" },
    { state: "read", values: {} },
  ]);
  const app = open(answer(), undefined, 1, undefined, file);
  await settle();
  expect(app.html()).toContain(
    "지금 Google 시트가 바쁩니다. 잠시 뒤 다시 시도해 주세요.",
  );
  app.back();
  await settle();
  expect(tokens).toHaveLength(2);
  expect(app.html()).not.toContain('class="problem"');
  // Signing out forgets what was read.
  app.now().signOut();
  expect(app.now().sheet).toBeUndefined();
});

test("once a base is tapped, the app does not step back under it", async () => {
  let reply = (_: Response) => {};
  vi.stubGlobal("fetch", () => new Promise((done) => (reply = done)));
  const app = open(answer(), undefined, 4, index, finds());
  await settle();
  const view = app.now().currency;
  expect(view?.state).toBe("ready");
  if (view?.state === "ready") view.pick("USD");
  reply(Response.json({ user: { emailAddress: "one@example.com" } }));
  await settle();
  expect(app.gone).toEqual([]);
});

// Waits until `ready` holds, or fails.
async function until(ready: () => boolean) {
  for (let i = 0; i < 50 && !ready(); i++) await settle();
  expect(ready()).toBe(true);
}

const confirm = (app: ReturnType<typeof open>) => {
  const view = app.now().currency;
  if (view?.state !== "ready") throw new Error("no base to confirm");
  view.confirm?.();
  return view;
};

// Signed in on the base-currency screen, the sheet made by `create`.
async function making(create: Sheet["create"]) {
  const app = open(answer(), undefined, 1, { load: index, create }, finds());
  await until(() => app.now().currency?.state === "ready");
  return app;
}

test("a tap makes the sheet once, locked till it ends; made, its ID is kept and Home opens", async () => {
  let end: (made: Made) => void = () => {};
  const create = vi.fn<Sheet["create"]>(
    () =>
      new Promise((done) => {
        end = done;
      }),
  );
  const app = await making(create);
  const tapped = confirm(app);
  confirm(app);
  if (tapped.state === "ready") tapped.pick("USD");
  expect(create).toHaveBeenCalledOnce();
  expect(create.mock.calls[0]?.[0]).toMatchObject({ base: "KRW" });
  expect(app.html().match(/<button[^>]*disabled/g)).toHaveLength(3);
  end({ state: "made", id: "s1", locale: "ko_KR" });
  await until(() => app.now().screen === "home");
  expect(kept.get("owlfolio.sheet")).toBe("s1");
});

test("the kept sheet, found again, opens on the next start, and sign-out forgets it", async () => {
  kept.set("owlfolio.sheet", "s9");
  const file = finds({ state: "open", id: "s9" });
  const app = open(answer(), undefined, 1, undefined, file);
  await until(() => app.now().screen === "home");
  expect(file.find.mock.calls[0]?.[0]).toBe("s9");
  app.now().signOut();
  expect(kept.has("owlfolio.sheet")).toBe(false);
  expect(app.now().screen).toBe("start");
});

test("sign-out forgets the unconfirmed trades kept, and the order on Trades stays (#459)", async () => {
  kept.set("owlfolio.sheet", "s9");
  kept.set(
    "owlfolio.unsaved",
    JSON.stringify([{ key: "k", sheet: "s9", cells: [], at: Date.now() }]),
  );
  kept.set("owlfolio.tradeSorting", "oldest");
  const file = finds({ state: "open", id: "s9" });
  const app = open(answer(), undefined, 1, undefined, file);
  await until(() => app.now().screen === "home");
  app.now().signOut();
  expect(kept.has("owlfolio.unsaved")).toBe(false);
  expect(kept.get("owlfolio.tradeSorting")).toBe("oldest");
});

test("a sheet made after sign-out is not kept", async () => {
  let end: (made: Made) => void = () => {};
  const app = await making(
    () =>
      new Promise((done) => {
        end = done;
      }),
  );
  confirm(app);
  app.now().signOut();
  end({ state: "made", id: "s1" });
  await settle();
  expect(kept.has("owlfolio.sheet")).toBe(false);
  expect(app.now().screen).toBe("start");
});

test("a sheet made whose locale was not read opens Home, saying nothing", async () => {
  const app = await making(async () => ({ state: "made", id: "s1" }));
  confirm(app);
  await until(() => app.now().screen === "home");
  expect(kept.get("owlfolio.sheet")).toBe("s1");
  expect(app.html()).not.toContain('role="alert"');
});

test("an ended sign-in while making asks for a sign-in, with one button and no retry", async () => {
  const app = await making(async () => ({ state: "signedOut" }));
  confirm(app);
  await until(() => app.html().includes("다시 로그인해 주세요."));
  const card = /class="problem">.*?<\/p>/.exec(app.html())?.[0] ?? "";
  expect(card.match(/<button/g)).toHaveLength(1);
  expect(card).toContain("Google로 로그인</button>");
});

test("a failure's retry tries again from the start, and the second try can open Home", async () => {
  const create = vi
    .fn<Sheet["create"]>(async () => ({ state: "made", id: "s2" }))
    .mockResolvedValueOnce({ state: "failed", step: "upload", offline: true });
  const app = await making(create);
  confirm(app);
  await until(() => app.html().includes("연결이 끊겨"));
  const card = /class="problem">.*?<\/p>/.exec(app.html())?.[0] ?? "";
  expect(card).toContain('<button type="button">다시 시도</button>');
  const view = app.now().currency;
  if (view?.state === "ready") view.retry?.();
  await until(() => app.now().screen === "home");
  expect(create).toHaveBeenCalledTimes(2);
});

test("sheets that turn up while the base is asked, restored from the bin, are searched again and listed", async () => {
  const two = [
    { id: "a", name: "owlfolio", changed: "2026-11-02T08:00:00Z" },
    { id: "b", name: "owlfolio", changed: "2026-12-01T08:00:00Z" },
  ];
  const file = finds();
  file.find.mockResolvedValueOnce({ state: "none" });
  file.find.mockResolvedValueOnce({ state: "pick", sheets: two });
  const create = vi.fn<Sheet["create"]>(async () => ({
    state: "several",
    count: 2,
  }));
  const app = open(answer(), undefined, 1, { load: index, create }, file);
  await until(() => app.now().currency?.state === "ready");
  confirm(app);
  await until(() => app.now().find?.state === "pick");
  expect(app.now().screen).toBe("find");
  expect(file.find).toHaveBeenCalledTimes(2);
  expect(kept.has("owlfolio.sheet")).toBe(false);
});

// Google and the app's own templates, as far as making the sheet goes:
// Drive under `drive.file` (only the app's marked files), Sheets answering
// the version gate and the locale, and Pages serving a workbook whose bytes
// say its language and base. It records every request; `lose` does a
// request and loses its answer.
class FakeGoogle {
  files: {
    id: string;
    mimeType: string;
    gate?: string;
    name?: string;
    modified?: string;
    trashed?: boolean;
  }[] = [];
  asked: { url: string; auth: string | null }[] = [];
  lose: (url: string) => boolean = () => false;
  // A converted file starts on Los Angeles (#167).
  zone = "America/Los_Angeles";
  private next = 1;

  fetch = async (url: string, init: RequestInit = {}) => {
    const auth = new Headers(init.headers).get("Authorization");
    this.asked.push({ url, auth });
    const answer = await this.answer(new URL(url, "https://pages"), init);
    if (this.lose(url)) throw new TypeError("Failed to fetch");
    return answer;
  };

  private async answer(u: URL, init: RequestInit) {
    const { pathname: path, searchParams: query } = u;
    if (path.endsWith(".xlsx")) {
      return new Response(
        /-(ko|en)-([A-Z]+)\.xlsx$/.exec(path)?.slice(1).join(":"),
      );
    }
    if (path.endsWith("/about")) return Response.json({ user: {} });
    if (path === "/drive/v3/files" && !init.method) {
      const kind = /mimeType='([^']+)'/.exec(query.get("q") ?? "")?.[1];
      const files = this.files.filter((f) => f.mimeType === kind && !f.trashed);
      return Response.json({
        files: files.map(({ id, name, modified }) => ({
          id,
          name,
          modifiedTime: modified,
        })),
      });
    }
    // One file by its ID: a binned one still answers (#157, experiment 9).
    const one = /^\/drive\/v3\/files\/([^/]+)$/.exec(path)?.[1];
    if (one) {
      const file = this.files.find((f) => f.id === one);
      if (!file) return new Response("{}", { status: 404 });
      return Response.json({ trashed: file.trashed ?? false });
    }
    if (path.endsWith("/files")) {
      const body = await new Response(init.body).text();
      const meta = JSON.parse(/\{.*\}/.exec(body)?.[0] ?? "{}");
      const gate = /\r\n\r\n(\w+:\w+)\r\n--/.exec(body)?.[1];
      const id = `f${this.next++}`;
      this.files.push({ id, mimeType: meta.mimeType, ...(gate && { gate }) });
      return Response.json({ id });
    }
    const gate = this.files.find((f) => path.includes(f.id))?.gate?.split(":");
    if (!gate) return new Response("{}", { status: 404 });
    const [lang, base] = gate;
    const range = (row: number) => ({
      ...(row && { startRowIndex: row }),
      endRowIndex: row + 1,
      endColumnIndex: 1,
    });
    if (path.endsWith(":batchGetByDataFilter")) {
      return Response.json({
        valueRanges: [8, lang, base].map((cell, row) => ({
          dataFilters: [{ gridRange: range(row) }],
          valueRange: { values: [[cell]] },
        })),
      });
    }
    if (path.endsWith(":batchUpdate")) {
      const body = JSON.parse(String(init.body));
      this.zone =
        body.requests[0].updateSpreadsheetProperties.properties.timeZone;
      return Response.json({});
    }
    if (query.get("fields") === "properties.timeZone") {
      return Response.json({ properties: { timeZone: this.zone } });
    }
    if (query.get("fields") === "properties.locale") {
      return Response.json({
        properties: { locale: lang === "ko" ? "ko_KR" : "en_US" },
      });
    }
    const names = ["owl_contract_version", "owl_language", "owl_base_currency"];
    return Response.json({
      namedRanges: names.map((name, row) => ({ name, range: range(row) })),
    });
  }

  sheets = () => this.files.filter((f) => f.mimeType === SPREADSHEET);
  uploads = () => this.asked.filter((a) => a.url.includes("/upload/"));
  // The searches of Drive by the mark.
  searches = () => this.asked.filter((a) => a.url.includes("/files?q="));
  // A sheet the app made before, as Drive holds it.
  made = (id: string, more: Partial<FakeGoogle["files"][number]> = {}) =>
    this.files.push({ id, mimeType: SPREADSHEET, gate: "ko:KRW", ...more });
}

const SPREADSHEET = "application/vnd.google-apps.spreadsheet";

// Each run against the fake Google, its title and the pages it drew.
const runs: [string, string[]][] = [];

async function withGoogle(title: string, google: FakeGoogle) {
  vi.stubGlobal("fetch", google.fetch);
  drawn = [];
  runs.push([title, drawn]);
  const app = open(answer(), undefined, 1, index);
  await until(() => app.now().currency?.state === "ready");
  return app;
}

afterEach(() => {
  drawn = undefined;
});

test("with an empty Drive, a tap makes one sheet, says each step, keeps its ID and opens Home", async () => {
  const google = new FakeGoogle();
  const app = await withGoogle("Empty Drive: made, then Home", google);
  confirm(app);
  confirm(app);
  await until(() => app.now().screen === "home");
  expect(google.uploads()).toHaveLength(1);
  expect(google.sheets()).toEqual([
    expect.objectContaining({ gate: "ko:KRW" }),
  ]);
  expect(kept.get("owlfolio.sheet")).toBe(google.sheets()[0]?.id);
  // Every request to Google carries the token; the app's own workbook, none.
  for (const { url, auth } of google.asked) {
    expect(auth).toBe(url.startsWith("https://") ? "Bearer ya29.secret" : null);
  }
  const first = (line: string) =>
    drawn?.findIndex((page) => page.includes(line)) ?? -1;
  const steps = [
    "이미 만든 시트를 찾는 중…",
    "템플릿을 받는 중…",
    "Drive에 시트를 만드는 중…",
    "시트를 확인하는 중…",
  ].map(first);
  expect(steps.every((at, i) => at > (steps[i - 1] ?? -1))).toBe(true);
});

test("a lost upload answer says the connection dropped; the retry finds that sheet and opens Home", async () => {
  const google = new FakeGoogle();
  google.lose = (url) => url.includes("/upload/");
  const app = await withGoogle("Upload answer lost: retry, then Home", google);
  confirm(app);
  await until(() => app.html().includes("연결이 끊겨"));
  expect(app.html()).toMatch(
    /class="problem">연결이 끊겨[^<]*<button type="button">다시 시도<\/button><\/p>/,
  );
  google.lose = () => false;
  const view = app.now().currency;
  if (view?.state === "ready") view.retry?.();
  await until(() => app.now().screen === "home");
  expect(google.sheets()).toHaveLength(1);
  expect(google.uploads()).toHaveLength(1);
});

// Signed in against the fake Google, the app looking for the sheet itself.
function signedIn(title: string, google: FakeGoogle) {
  vi.stubGlobal("fetch", google.fetch);
  drawn = [];
  runs.push([title, drawn]);
  return open(answer(), undefined, 1, index);
}

test("with none remembered, the one marked sheet, moved and renamed, opens with no base asked", async () => {
  const google = new FakeGoogle();
  google.made("s7", { name: "my money" });
  const app = signedIn("One sheet found: Home", google);
  await until(() => app.now().screen === "home");
  expect(kept.get("owlfolio.sheet")).toBe("s7");
  expect(drawn?.some((page) => page.includes("기준 통화"))).toBe(false);
});

test("with none remembered and two marked sheets, both are listed; neither opens till one is picked, then it is remembered", async () => {
  const google = new FakeGoogle();
  google.made("a", { name: "owlfolio", modified: "2026-11-02T08:00:00Z" });
  google.made("b", { name: "trying", modified: "2026-12-09T18:30:00Z" });
  const app = signedIn("Two sheets: the person picks", google);
  await until(() => app.now().find?.state === "pick");
  const html = app.html();
  expect(html).toContain("어느 시트를 열까요?");
  expect(html).toContain("<span>owlfolio</span>");
  expect(html).toContain("<span>trying</span>");
  expect(html.match(/마지막 수정 \d{4}-\d\d-\d\d \d\d:\d\d/g)).toHaveLength(2);
  await settle();
  expect(app.now().screen).toBe("find");
  expect(kept.has("owlfolio.sheet")).toBe(false);
  const view = app.now().find;
  if (view?.state === "pick") view.pick("b");
  expect(app.now().screen).toBe("home");
  expect(kept.get("owlfolio.sheet")).toBe("b");
  expect(google.uploads()).toEqual([]);
});

test("a quick second tap on the list, on either card, changes nothing: the first pick is read and remembered", async () => {
  const google = new FakeGoogle();
  google.made("a");
  google.made("b");
  const app = signedIn("Two sheets: a double tap", google);
  await until(() => app.now().find?.state === "pick");
  // Both taps land on the list as it was drawn, before Home replaces it.
  const view = app.now().find;
  if (view?.state !== "pick") throw new Error("no list");
  view.pick("a");
  view.pick("b");
  expect(kept.get("owlfolio.sheet")).toBe("a");
  await until(() => app.now().sheet?.readAt !== undefined);
  expect(app.now().sheet?.url).toContain("/d/a/");
  // Sheet b is never read: no request names its file.
  expect(
    google.asked.some((asked) => /\/(files|spreadsheets)\/b\b/.test(asked.url)),
  ).toBe(false);
});

test("a kept sheet out of the bin opens Home with no search of Drive", async () => {
  const google = new FakeGoogle();
  google.made("s9");
  google.made("s10");
  kept.set("owlfolio.sheet", "s9");
  const app = signedIn("Kept sheet: Home", google);
  await until(() => app.now().screen === "home");
  expect(google.searches()).toEqual([]);
  expect(app.now().sheet?.url).toContain("/d/s9/");
});

test("a kept sheet in the bin is not opened: the search runs as if none were kept", async () => {
  const google = new FakeGoogle();
  google.made("s9", { trashed: true });
  kept.set("owlfolio.sheet", "s9");
  const app = signedIn("Kept sheet in the bin: the base is asked", google);
  await until(() => app.now().currency?.state === "ready");
  expect(google.searches()).toHaveLength(1);
  expect(kept.has("owlfolio.sheet")).toBe(false);
  // With no marked sheet, the offer of a new one says where the old one is,
  // first (#328).
  const html = app.html();
  expect(html).toContain(`<p>${BINNED}</p><p>합계를 어느 통화로 볼까요?</p>`);
  expect(html).toContain("시트 만들기</button>");
});

const BINNED =
  "쓰던 시트가 구글 드라이브 휴지통에 있습니다. 되살리려면 드라이브에서 복원해 주세요.";

test("a kept sheet restored from the bin is found by the search at the next opening, with no base asked", async () => {
  const google = new FakeGoogle();
  google.made("s9", { trashed: true });
  kept.set("owlfolio.sheet", "s9");
  const binned = signedIn("Kept sheet in the bin, then restored", google);
  await until(() => binned.now().currency?.state === "ready");
  expect(binned.html()).toContain(BINNED);
  expect(kept.has("owlfolio.sheet")).toBe(false);
  const [sheet] = google.sheets();
  if (sheet) sheet.trashed = false;
  const app = signedIn("Restored: the next opening finds it", google);
  await until(() => app.now().screen === "home");
  expect(kept.get("owlfolio.sheet")).toBe("s9");
  expect(drawn?.some((page) => page.includes("기준 통화"))).toBe(false);
});

test.each([
  ["none kept", undefined],
  ["the kept one gone", "deleted"],
])(
  "with %s and no marked sheet, the base is asked with nothing said of a bin",
  async (said, id) => {
    const google = new FakeGoogle();
    if (id) kept.set("owlfolio.sheet", id);
    const app = signedIn(`No sheet, ${said}: the base is asked`, google);
    await until(() => app.now().currency?.state === "ready");
    expect(app.html()).not.toContain("휴지통");
    expect(app.html()).toContain("<p>합계를 어느 통화로 볼까요?</p>");
  },
);

test("a search that failed says so with a retry, and the retry can open Home", async () => {
  const google = new FakeGoogle();
  google.made("s7");
  google.lose = (url) => url.includes("/files?q=");
  const app = signedIn("Search failed: retry, then Home", google);
  await until(() => app.now().find?.state === "failed");
  expect(app.html()).toMatch(
    /class="problem">연결이 끊겨 시트를 찾아보지 못했습니다[^<]*<button type="button">다시 시도<\/button><\/p>/,
  );
  google.lose = () => false;
  const view = app.now().find;
  if (view?.state === "failed") view.retry();
  await until(() => app.now().screen === "home");
  expect(kept.get("owlfolio.sheet")).toBe("s7");
});

const phone = Intl.DateTimeFormat().resolvedOptions().timeZone;

test("a made sheet is set to the phone's zone before Home, and nothing is asked after", async () => {
  const google = new FakeGoogle();
  const app = await withGoogle("Made, time zone set", google);
  confirm(app);
  await until(() => app.now().screen === "home");
  expect(google.zone).toBe(phone);
  await until(() => app.now().sheet?.readAt !== undefined);
  expect(app.now().zone).toBeUndefined();
  // The screen knows the zone the sheet reads, though nothing was asked.
  await until(() => app.now().sheetZone !== undefined);
  expect(app.now().sheetZone).toBe(phone);
});

test("a kept sheet on another zone asks once; keep leaves it, and signing out forgets the pair with the ID", async () => {
  const google = new FakeGoogle();
  google.files.push({ id: "s9", mimeType: SPREADSHEET, gate: "ko:KRW" });
  google.zone = "America/Los_Angeles";
  vi.stubGlobal("fetch", google.fetch);
  kept.set("owlfolio.sheet", "s9");
  const app = open(answer(), undefined, 1, index);
  await until(() => app.now().zone !== undefined);
  expect(app.html()).toContain("America/Los_Angeles");
  expect(app.now().sheetZone).toBe("America/Los_Angeles");
  app.now().zone?.keep();
  expect(app.now().zone).toBeUndefined();
  // Kept: the sheet still reads Los Angeles, and the screen knows it.
  expect(app.now().sheetZone).toBe("America/Los_Angeles");
  expect(google.zone).toBe("America/Los_Angeles");
  expect(JSON.parse(kept.get("owlfolio.zone") ?? "null")).toEqual({
    id: "s9",
    sheet: "America/Los_Angeles",
    device: phone,
  });
  app.now().signOut();
  expect(kept.has("owlfolio.zone")).toBe(false);
  expect(kept.has("owlfolio.sheet")).toBe(false);
});

test("a kept sheet of another contract version is asked and set nothing", async () => {
  const google = new FakeGoogle();
  google.files.push({ id: "s9", mimeType: SPREADSHEET, gate: "ko:KRW" });
  vi.stubGlobal("fetch", google.fetch);
  kept.set("owlfolio.sheet", "s9");
  const app = open(answer(), undefined, 1, index, {
    id: () => "s9",
    open: () => ({ read: async () => ({ state: "other", sheet: 3, app: 8 }) }),
  });
  await until(() => app.now().sheet?.other !== undefined);
  expect(app.now().zone).toBeUndefined();
  expect(app.now().sheetZone).toBeUndefined();
  expect(google.asked.filter((a) => a.url.includes("timeZone"))).toEqual([]);
});

test("a later open with the kept sheet downloads no workbook", async () => {
  const google = new FakeGoogle();
  google.files.push({ id: "s9", mimeType: SPREADSHEET, gate: "ko:KRW" });
  vi.stubGlobal("fetch", google.fetch);
  kept.set("owlfolio.sheet", "s9");
  const app = open(answer(), undefined, 1, index);
  await until(() => app.now().sheet?.readAt !== undefined);
  expect(app.now().screen).toBe("home");
  expect(google.asked.filter((a) => a.url.endsWith(".xlsx"))).toEqual([]);
});

test("after the upload no workbook is kept in the browser's storage", async () => {
  const session = new Map<string, string>();
  vi.stubGlobal("sessionStorage", storage(session));
  const google = new FakeGoogle();
  const app = await withGoogle("Made, nothing kept", google);
  confirm(app);
  await until(() => app.now().screen === "home");
  // The fake's workbook for Korean and won is the text "ko:KRW".
  expect(google.asked.filter((a) => a.url.endsWith(".xlsx"))).toHaveLength(1);
  const stored = [...kept.values(), ...session.values()];
  expect(stored.some((value) => value.includes("ko:KRW"))).toBe(false);
});

// A sheet behind a Google that, as Google does, answers 401 to any token but
// the one it last gave, reads and writes alike (#177).
function expiring() {
  const google = { valid: "ya29.secret", writes: [] as unknown[] };
  const values = {
    owl_kinds: [["Deposit"], ["Withdrawal"], ["Buy"], ["Sell"]],
    owl_accounts: [["Brokerage"]],
    owl_currency_list: [["KRW"]],
  };
  const file: SheetFile = {
    id: () => "sheet-1",
    open: (_, token) => ({
      read: async () =>
        token() === google.valid
          ? { state: "read", values }
          : { state: "signedOut" },
    }),
    write: (_, token) => ({
      save: async (row) => {
        if (token() !== google.valid) return { state: "signedOut" };
        google.writes.push(row);
        return { state: "saved", id: "tA1", index: 0, retries: 0 };
      },
      find: async () => ({ state: "failed" }),
      edit: async () => ({ state: "failed" }),
      check: async () => ({ state: "failed" }),
    }),
  };
  return { google, file };
}

const TYPED = {
  draft: {
    kind: "buy" as const,
    date: 46000,
    account: "Brokerage",
    code: "005930",
    currency: "KRW",
    quantity: "2,5",
    amount: "1000",
    fee: "",
    note: "half typed",
  },
  dateTouched: true,
  earlier: "tA0",
};

test("a sign-in keeps the form's input; the silent answer's opening puts it back in the form, once", async () => {
  const { google, file } = expiring();
  named();
  const app = open(answer(), undefined, 1, undefined, file);
  await settle();
  app.now().go("add");
  app.now().sheet?.unsaved?.(true, () => TYPED);
  app.now().signIn?.();
  expect(app.how).toEqual(["assign"]);
  // Google's silent answer, as the step back's renewal gets: the app opens
  // anew, signed in, on the form. Google refuses the token before it.
  google.valid = "ya29.new";
  const back = open(silently(), undefined, 1, undefined, file);
  await settle();
  await settle();
  expect(back.now().screen).toBe("add");
  expect(back.now().sheet?.restored).toEqual(TYPED);
  back.now().choose("en");
  const html = back.html();
  expect(html).toContain("Signed in again. Press Save to save it.");
  expect(html).toContain('value="005930"');
  expect(html).toContain('value="2,5"');
  // Given out once: "back" to Home and in again starts empty.
  expect(kept.has("owlfolio.draft")).toBe(false);
  back.stepBack();
  expect(back.now().screen).toBe("home");
  expect(back.now().sheet?.restored).toBeUndefined();
  // Once each opening: input kept again is not put back by a later Home.
  kept.set(
    "owlfolio.draft",
    JSON.stringify({ sheet: "sheet-1", form: TYPED, at: Date.now() }),
  );
  back.now().go("add");
  back.stepBack();
  await settle();
  expect(back.now().screen).toBe("home");
  await back.now().sheet?.save?.([46000, "Buy"]);
  expect(google.writes).toEqual([[46000, "Buy"]]);
});

test("a 401 on a save writes nothing; signing in again keeps the input and asks silently, or by a tap with no account kept", async () => {
  const { google, file } = expiring();
  named();
  const app = open(answer(), undefined, 1, undefined, file);
  await settle();
  app.now().go("add");
  app.now().sheet?.unsaved?.(true, () => TYPED);
  google.valid = "ya29.new"; // the hour is up: Google refuses the old token
  const done = await app.now().sheet?.save?.([46000, "Buy"]);
  expect(done).toEqual({ state: "again", why: "signedOut" });
  expect(google.writes).toEqual([]);
  expect(app.left).toEqual([]); // nothing leaves until asked
  app.now().sheet?.renew?.();
  const asked = new URL(app.left[0] ?? "").searchParams;
  expect(asked.get("prompt")).toBe("none");
  expect(asked.get("login_hint")).toBe("one@example.com");
  expect(JSON.parse(kept.get("owlfolio.draft") ?? "{}").form).toEqual(TYPED);
  // With no account kept, Google is asked by a tap, the input kept as well.
  kept.delete("owlfolio.account");
  kept.delete("owlfolio.draft");
  app.now().sheet?.renew?.();
  expect(app.how).toEqual(["replace", "assign"]);
  expect(JSON.parse(kept.get("owlfolio.draft") ?? "{}").form).toEqual(TYPED);
});

test("a silent renewal never leaves a form holding input; with that input kept, it does", async () => {
  const { file } = expiring();
  named();
  const app = open(answer(), undefined, 1, undefined, file);
  await settle();
  app.now().go("add");
  app.now().sheet?.unsaved?.(true, () => TYPED);
  // The step back of a tapped sign-in arriving: the place silent renewal runs.
  kept.set("owlfolio.signin.back", "going");
  app.shown(true);
  expect(app.left).toEqual([]);
  // The page a sign-in from the form left, brought back as it was.
  kept.set(
    "owlfolio.draft",
    JSON.stringify({ sheet: "sheet-1", form: TYPED, at: Date.now() }),
  );
  kept.set("owlfolio.signin.back", "going");
  app.shown(true);
  expect(app.how).toEqual(["replace"]);
});

test("a form with nothing typed is kept too when a delete waits for a sign-in (#180)", async () => {
  const { file } = expiring();
  named();
  const app = open(answer(), undefined, 1, undefined, file);
  await settle();
  app.now().go("add");
  app.now().sheet?.unsaved?.(false, () => TYPED);
  // No silent renewal drops it.
  kept.set("owlfolio.signin.back", "going");
  app.shown(true);
  expect(app.left).toEqual([]);
  app.now().sheet?.renew?.();
  expect(JSON.parse(kept.get("owlfolio.draft") ?? "{}").form).toEqual(TYPED);
  // Back from Google and left unasked: a later sign-in does not open it.
  app.stepBack();
  expect(kept.has("owlfolio.draft")).toBe(false);
});

test("kept input goes back only to its sheet, and sign-out forgets it", async () => {
  kept.set(
    "owlfolio.draft",
    JSON.stringify({ sheet: "other", form: TYPED, at: Date.now() }),
  );
  const { file } = expiring();
  const app = open(answer(), undefined, 1, undefined, file);
  await settle();
  expect(app.now().screen).toBe("home");
  expect(kept.has("owlfolio.draft")).toBe(true);
  app.now().signOut();
  expect(kept.has("owlfolio.draft")).toBe(false);
});

// Back from Google's page to this page as it was, the input saved or
// discarded there: the next opening must not offer it again (a second row).
test("an edit kept over a sign-in opens again over Trades, with the row as it opened", async () => {
  const { google, file } = expiring();
  named();
  const app = open(answer(), undefined, 1, undefined, file);
  await settle();
  const form = {
    draft: { ...TYPED.draft, code: "AAPL", amount: "3000" },
    dateTouched: true,
    edit: { cells: TRADE, tried: [EDIT.next], yours: { note: "mine" } },
  };
  app.now().sheet?.unsaved?.(true, () => form);
  app.now().signIn?.();
  google.valid = "ya29.new";
  const back = open(silently(), undefined, 1, undefined, file);
  await settle();
  await settle();
  expect(back.now().screen).toBe("edit");
  const edit = back.now().sheet?.edit;
  expect(edit?.restored).toBe(true);
  expect(edit?.start.opened).toMatchObject({ id: "tA1", cells: TRADE });
  expect(edit && keptEdit(edit.start)).toEqual(form);
  // Once: "back" to Trades opens nothing again.
  back.stepBack();
  expect(back.now().screen).toBe("trades");
  expect(back.now().sheet?.edit).toBeUndefined();
  expect(kept.has("owlfolio.draft")).toBe(false);
});

test("kept input saved or discarded since is never put back", async () => {
  const draft = JSON.stringify({
    sheet: "sheet-1",
    form: TYPED,
    at: Date.now(),
  });
  const { file } = expiring();
  const app = open(answer(), undefined, 1, undefined, file);
  await settle();
  kept.set("owlfolio.draft", draft);
  await app.now().sheet?.save?.([46000, "Buy"]);
  expect(kept.has("owlfolio.draft")).toBe(false);
  kept.set("owlfolio.draft", draft);
  app.now().go("add");
  app.now().sheet?.unsaved?.(true, () => TYPED);
  app.stepBack();
  app.stepForward();
  app.now().sheet?.asking?.leave();
  expect(kept.has("owlfolio.draft")).toBe(false);
});

// A tapped sign-in with no step back after it, so the page it returns to puts
// the input back itself: the address could not be read, or a step back was
// already taken and its renewal failed.
test.each([
  ["no address", () => vi.stubGlobal("fetch", async () => Response.error())],
  ["a step back taken", () => kept.set("owlfolio.signin.back", "went")],
])(
  "the start screen's sign-in keeps the form's input too, %s",
  async (_, set) => {
    named();
    set();
    const { file } = expiring();
    const app = open(answer(), undefined, 1, undefined, file);
    await settle();
    app.now().go("add");
    app.now().sheet?.unsaved?.(true, () => TYPED);
    app.now().signIn?.();
    expect(app.how).toEqual(["assign"]);
    const state = new URL(app.left[0] ?? "").searchParams.get("state");
    const back = open(
      `#state=${state}&access_token=ya29.secret&expires_in=3599`,
      undefined,
      1,
      undefined,
      file,
    );
    await settle();
    await settle();
    expect(back.now().screen).toBe("add");
    expect(back.now().sheet?.restored).toEqual(TYPED);
  },
);

const PRICE = { code: "005930", text: "1,500" };

test("a sign-in keeps a holding's typed price; the answer's opening opens Holdings with it, once", async () => {
  const { google, file } = expiring();
  named();
  const app = open(answer(), undefined, 1, undefined, file);
  await settle();
  app.now().sheet?.typed?.(PRICE);
  app.now().signIn?.();
  expect(app.how).toEqual(["assign"]);
  google.valid = "ya29.new";
  const back = open(silently(), undefined, 1, undefined, file);
  await settle();
  await settle();
  expect(back.now().screen).toBe("holdings");
  expect(back.now().sheet?.restoredPrice).toEqual(PRICE);
  expect(kept.has("owlfolio.price")).toBe(false);
  // The trip itself writes nothing.
  expect(google.writes).toEqual([]);
  // Over Home; once it is left, a later visit gets nothing back.
  back.stepBack();
  expect(back.now().screen).toBe("home");
  back.now().go("holdings");
  expect(back.now().sheet?.restoredPrice).toBeUndefined();
});

test("input kept over an hour ago is not given back, and is dropped without a word (#381)", async () => {
  const { google, file } = expiring();
  named();
  const app = open(answer(), undefined, 1, undefined, file);
  await settle();
  app.now().sheet?.typed?.(PRICE);
  app.now().signIn?.();
  // Given up at Google; the next opening comes over an hour later.
  const at = Date.now() - 60 * 60 * 1000 - 1;
  kept.set(
    "owlfolio.draft",
    JSON.stringify({ sheet: "sheet-1", form: TYPED, at }),
  );
  kept.set(
    "owlfolio.price",
    JSON.stringify({ sheet: "sheet-1", typed: PRICE, at }),
  );
  google.valid = "ya29.new";
  const back = open(silently(), undefined, 1, undefined, file);
  await settle();
  await settle();
  expect(back.now().screen).toBe("home");
  expect(back.now().sheet?.restored).toBeUndefined();
  expect(back.now().sheet?.restoredPrice).toBeUndefined();
  expect(back.now().failure).toBeUndefined();
  expect(kept.has("owlfolio.draft")).toBe(false);
  expect(kept.has("owlfolio.price")).toBe(false);
});

test("a field let go keeps no price; another sheet's stays, and sign-out forgets it", async () => {
  const { file } = expiring();
  named();
  const app = open(answer(), undefined, 1, undefined, file);
  await settle();
  app.now().sheet?.typed?.(PRICE);
  app.now().sheet?.typed?.(undefined);
  app.now().signIn?.();
  expect(kept.has("owlfolio.price")).toBe(false);
  kept.set(
    "owlfolio.price",
    JSON.stringify({ sheet: "other", typed: PRICE, at: Date.now() }),
  );
  const again = open(answer(), undefined, 1, undefined, file);
  await settle();
  expect(again.now().sheet?.restoredPrice).toBeUndefined();
  expect(kept.has("owlfolio.price")).toBe(true);
  again.now().signOut();
  expect(kept.has("owlfolio.price")).toBe(false);
});

test("a kept price is dropped when the answer's opening has left Home before it is given back", async () => {
  const { file } = expiring();
  named();
  const app = open(answer(), undefined, 1, undefined, file);
  await settle();
  app.now().sheet?.typed?.(PRICE);
  app.now().signIn?.();
  const back = open(silently(), undefined, 1, undefined, file);
  back.now().go("trades");
  await settle();
  expect(back.now().sheet?.restoredPrice).toBeUndefined();
  expect(kept.has("owlfolio.price")).toBe(false);
});

// With OWLFOLIO_PREVIEW set to a file's path, the runs above are written
// there as one page, screen after screen, in the app's own CSS.
afterAll(() => {
  const path = process.env.OWLFOLIO_PREVIEW;
  if (!path) return;
  const css = readFileSync(new URL("./style.css", import.meta.url), "utf8");
  const shots = (pages: string[]) =>
    pages
      .filter((page, i) => page !== pages[i - 1])
      .map((page) => `<div class="shot">${page}</div>`)
      .join("");
  writeFileSync(
    path,
    `<!doctype html><meta charset="utf-8"><title>owlfolio: making the sheet</title><style>${css}
body{padding:16px}.run{display:flex;flex-wrap:wrap;gap:16px;margin-bottom:32px}
h2{width:100%;font:600 18px system-ui;color:#ffe2b0}
.shot{width:390px;height:720px;overflow:hidden;outline:1px solid #2c2c33;transform:translateZ(0)}</style>${runs
      .map(
        ([title, pages]) =>
          `<section class="run"><h2>${title}</h2>${shots(pages)}</section>`,
      )
      .join("")}`,
  );
});
