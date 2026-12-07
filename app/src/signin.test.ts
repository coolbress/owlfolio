import { afterEach, beforeEach, expect, test, vi } from "vitest";
import google from "../google.json" with { type: "json" };
import { readAnswer, rememberAccount, startSignIn } from "./signin";

let local: Map<string, string>;

function storage(kept: Map<string, string>) {
  return {
    getItem: (key: string) => kept.get(key) ?? null,
    setItem: (key: string, value: string) => kept.set(key, value),
    removeItem: (key: string) => kept.delete(key),
  };
}

beforeEach(() => {
  local = new Map();
  vi.stubGlobal("localStorage", storage(local));
});
afterEach(() => vi.unstubAllGlobals());

// The address the app leaves for.
function leftFor(): URL {
  const left: string[] = [];
  startSignIn((url) => left.push(url));
  return new URL(left[0] ?? "");
}

test("sign-in leaves for Google asking for drive.file only", () => {
  const url = leftFor();
  expect(url.origin + url.pathname).toBe(
    "https://accounts.google.com/o/oauth2/v2/auth",
  );
  const { state, ...asked } = Object.fromEntries(url.searchParams);
  // No include_granted_scopes: nothing granted before comes along.
  expect(asked).toEqual({
    client_id: google.clientId,
    // Written out: this is the address registered on the Google client.
    redirect_uri: "https://coolbress.github.io/owlfolio/",
    response_type: "token",
    scope: "https://www.googleapis.com/auth/drive.file",
  });
  expect(state).toMatch(/^[0-9a-f-]{36}$/);
});

test("each sign-in has its own state", () => {
  expect(leftFor().searchParams.get("state")).not.toBe(
    leftFor().searchParams.get("state"),
  );
});

// Google's answer to the sign-in just started, as the address's fragment.
function answer(more: Record<string, string> = {}): string {
  const state = leftFor().searchParams.get("state") ?? "";
  const good = { state, access_token: "ya29.secret", expires_in: "3599" };
  return new URLSearchParams({ ...good, ...more }).toString();
}

test("a good return gives the token and when it ends, once", () => {
  vi.spyOn(Date, "now").mockReturnValue(1_000_000);
  const fragment = answer();
  expect(readAnswer(fragment)).toEqual({
    token: "ya29.secret",
    expiresAt: 1_000_000 + 3_599_000,
  });
  // The state is used up: the same answer is not taken twice.
  expect(readAnswer(fragment)).toEqual({ failed: "failed" });
});

test.each<[string, () => string]>([
  ["another state", () => answer({ state: "not-ours" })],
  ["no state", () => answer({ state: "" })],
  ["nothing started here", () => "access_token=ya29.secret&expires_in=3599"],
  ["no lifetime", () => answer({ expires_in: "" })],
])("a return with %s holds no token", (_, fragment) => {
  expect(readAnswer(fragment())).toEqual({ failed: "failed" });
});

test.each([
  ["error=access_denied", "cancelled"],
  ["error=invalid_scope", "failed"],
])("%s reads as %s", (fragment, failed) => {
  expect(readAnswer(fragment)).toEqual({ failed });
});

// Drive's answer to `about.get`, and the requests made for it.
function drive(emailAddress: string, status = 200) {
  const request = vi.fn(async (_url: string, _init: RequestInit) =>
    Response.json({ user: { emailAddress } }, { status }),
  );
  vi.stubGlobal("fetch", request);
  return request;
}

test("the signed-in address is kept, and another account replaces it", async () => {
  const request = drive("one@example.com");
  await rememberAccount("ya29.secret");
  expect(request).toHaveBeenCalledWith(
    "https://www.googleapis.com/drive/v3/about?fields=user(emailAddress)",
    { headers: { Authorization: "Bearer ya29.secret" } },
  );
  expect([...local.values()]).toEqual(["one@example.com"]);
  drive("two@example.com");
  await rememberAccount("ya29.other");
  expect([...local.values()]).toEqual(["two@example.com"]);
});

test.each<[string, () => void]>([
  ["refuses", () => drive("", 403)],
  ["names no address", () => drive("")],
  [
    "cannot be reached",
    () => vi.stubGlobal("fetch", () => Promise.reject(new TypeError())),
  ],
])("when Drive %s, the last account's address is not left", async (_, stub) => {
  drive("one@example.com");
  await rememberAccount("ya29.secret");
  stub();
  await rememberAccount("ya29.other");
  expect([...local.values()]).toEqual([]);
});

test("the token is not put in any storage, cookie or cache", async () => {
  const session = new Map<string, string>();
  const page = { cookie: "" };
  const caches = { open: vi.fn() };
  vi.stubGlobal("sessionStorage", storage(session));
  vi.stubGlobal("document", page);
  vi.stubGlobal("caches", caches);
  drive("one@example.com");
  const got = readAnswer(answer());
  if (!("token" in got)) throw new Error("no token to look for");
  await rememberAccount(got.token);
  expect([...local.values()].join()).not.toContain(got.token);
  expect([...session.values()].join()).not.toContain(got.token);
  expect(page.cookie).toBe("");
  expect(caches.open).not.toHaveBeenCalled();
});

test("a phone that refuses storage does not leave for Google", () => {
  // Its answer could never be matched: the person would go round for nothing.
  vi.stubGlobal("localStorage", {
    ...storage(local),
    setItem: () => {
      throw new Error("SecurityError");
    },
  });
  const leave = vi.fn();
  expect(startSignIn(leave)).toBe(false);
  expect(leave).not.toHaveBeenCalled();
});
