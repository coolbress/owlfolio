import { renderToString } from "preact-render-to-string";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { App } from "./App";
import { openSession, type View } from "./session";

let kept: Map<string, string>;
// Drive never answers: the screen must not wait for the account's address.
const drive = vi.fn(() => new Promise(() => {}));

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
function open(hash = "", ready?: boolean) {
  let url = hash;
  let view: View | undefined;
  const left: string[] = [];
  const how: string[] = [];
  const browser = {
    location: {
      get hash() {
        return url;
      },
    },
    history: {
      state: null,
      pushState: (_: unknown, __: string, to: string) => {
        url = to;
      },
      replaceState: (_: unknown, __: string, to: string) => {
        url = to;
      },
      go: () => {},
    },
    addEventListener: () => {},
  };
  const session = openSession(
    browser,
    (next) => {
      view = next;
    },
    (to, by) => {
      left.push(to);
      how.push(by);
    },
    ready,
  );
  const now = () => {
    if (!view) throw new Error("nothing was drawn");
    return view;
  };
  return {
    ...session,
    left,
    how,
    now,
    hash: () => url,
    html: () => renderToString(<App {...now()} />),
  };
}

// The answer to a sign-in started from this phone.
function answer(more = "access_token=ya29.secret&expires_in=3599"): string {
  const first = open();
  first.now().signIn?.();
  const state = new URL(first.left[0] ?? "").searchParams.get("state");
  return `#state=${state}&${more}`;
}

test("a good return is signed in, with no token left in the address", () => {
  const app = open(answer());
  expect(app.now().screen).toBe("currency");
  expect(app.hash()).toBe("#/currency");
  expect(app.held()).toMatchObject({
    token: "ya29.secret",
    expiresAt: expect.any(Number),
  });
  // The account's address is asked for.
  expect(drive).toHaveBeenCalledOnce();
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

test("with the app's client ID the button can be pressed", () => {
  const app = open();
  expect(app.html()).toContain(
    '<button type="button">Google로 로그인</button>',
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
    '<button type="button" disabled>Google로 로그인</button>',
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
  expect(app.now().screen).toBe("currency");
  expect(app.hash()).toBe("#/currency");
  expect(app.held()?.token).toBe("ya29.new");
  expect(app.left).toEqual([]);
  // The address stays: asked again, a slow Drive could leave none behind.
  expect(drive).not.toHaveBeenCalled();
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

test("with no kept address, opening shows the start screen and stays", () => {
  const app = open();
  expect(app.left).toEqual([]);
  expect(app.html()).toContain("Google로 로그인</button>");
});
