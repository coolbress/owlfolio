import { renderToString } from "preact-render-to-string";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { App } from "./App";
import { openSession, type View } from "./session";

let kept: Map<string, string>;
// Drive never answers: the screen must not wait for the account's address.
const drive = vi.fn(() => new Promise(() => {}));

beforeEach(() => {
  kept = new Map();
  vi.stubGlobal("localStorage", {
    getItem: (key: string) => kept.get(key) ?? null,
    setItem: (key: string, value: string) => kept.set(key, value),
    removeItem: (key: string) => kept.delete(key),
  });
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
    (to) => left.push(to),
    ready,
  );
  const now = () => {
    if (!view) throw new Error("nothing was drawn");
    return view;
  };
  return {
    ...session,
    left,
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
