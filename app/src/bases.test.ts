import { afterEach, expect, test, vi } from "vitest";
import { openCurrency, type Sheet } from "./bases";
import type { Made, Step } from "./create";
import type { Base } from "./format";
import type { Template } from "./templates";
import type { Language } from "./words";

afterEach(() => {
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
});

const settle = () => new Promise((done) => setTimeout(done));

const index = (...bases: string[]): Template[] =>
  (["ko", "en"] as const).flatMap((lang) =>
    bases.map((base) => ({
      lang,
      base: base as Base,
      file: `owlfolio-${lang}-${base}.xlsx`,
      contractVersion: 8,
      commit: "abc123",
    })),
  );

// The screen of a phone whose first language is `tag`, once the index is read.
async function open(
  tag = "ko-KR",
  language: Language = "ko",
  sheet: Partial<Sheet> = {},
) {
  vi.stubGlobal("navigator", { languages: [tag, "en-US"] });
  vi.stubEnv("TZ", "Asia/Seoul");
  const touched = vi.fn();
  const screen = openCurrency(
    {
      load: async () => index("KRW", "USD"),
      create: () => new Promise(() => {}),
      ...sheet,
    },
    () => {},
    touched,
  );
  screen.open();
  await settle();
  const view = () => screen.view(language);
  const ready = () => {
    const now = view();
    if (now.state !== "ready") throw new Error(`the screen is ${now.state}`);
    return now;
  };
  return { ...screen, view, ready, touched, viewIn: screen.view };
}

test("the choices are the index's bases, in its order", async () => {
  expect((await open()).ready().bases).toEqual(["KRW", "USD"]);
  const more = await open("ko-KR", "ko", {
    load: async () => index("USD", "EUR", "KRW"),
  });
  expect(more.ready().bases).toEqual(["USD", "EUR", "KRW"]);
});

test("only the shown language's entries are offered", async () => {
  const screen = await open("ko-KR", "en", {
    load: async () =>
      index("KRW", "USD").filter((t) => t.lang === "ko" || t.base === "USD"),
  });
  expect(screen.ready().bases).toEqual(["USD"]);
  // The region's base is not offered here: nothing is chosen for the person.
  expect(screen.ready().chosen).toBeUndefined();
});

test.each([
  ["ko-KR", "KRW"],
  ["en-US", "USD"],
  ["de-DE", undefined],
  ["ja-JP", undefined],
  // No region in the first language: the second one's is not taken.
  ["ko", undefined],
  // Not a language tag: no region, and the screen still draws.
  ["ko_KR", undefined],
  ["", undefined],
])("%s preselects as its region says", async (tag, base) => {
  const { chosen, confirm } = (await open(tag)).ready();
  expect(chosen).toBe(base);
  expect(confirm === undefined).toBe(base === undefined);
});

test("a tap on a choice selects it", async () => {
  const screen = await open("de-DE");
  screen.ready().pick("USD" as Base);
  expect(screen.ready().chosen).toBe("USD");
  expect(screen.ready().confirm).toBeDefined();
  expect(screen.touched).toHaveBeenCalled();
});

test("a base the shown language does not offer is not kept", async () => {
  const screen = await open("de-DE", "ko", {
    load: async () =>
      index("KRW", "USD").filter((t) => t.lang === "ko" || t.base === "KRW"),
  });
  screen.ready().pick("USD" as Base);
  expect(screen.viewIn("en")).not.toHaveProperty("chosen");
  expect(screen.viewIn("en")).not.toHaveProperty("confirm");
});

test("confirming makes the sheet once, with what the screen shows and the index", async () => {
  const create = vi.fn<Sheet["create"]>(() => new Promise(() => {}));
  const screen = await open("ko-KR", "en", { create });
  const { confirm } = screen.ready();
  confirm?.();
  confirm?.();
  expect(create.mock.calls).toEqual([
    [
      { base: "KRW", language: "en", zone: "Asia/Seoul" },
      index("KRW", "USD"),
      expect.any(Function),
    ],
  ]);
  expect(screen.ready()).toMatchObject({ making: true });
  // Locked: no confirm, no retry, and a pick is not taken.
  expect(screen.ready().confirm).toBeUndefined();
  expect(screen.ready().retry).toBeUndefined();
  screen.ready().pick("USD" as Base);
  expect(screen.ready().chosen).toBe("KRW");
});

test("each step is shown while it runs, and none once the try ends", async () => {
  let tell: (step: Step) => void = () => {};
  let end: (made: Made) => void = () => {};
  const screen = await open("ko-KR", "ko", {
    create: (_, __, step) => {
      tell = step;
      return new Promise((done) => {
        end = done;
      });
    },
  });
  screen.ready().confirm?.();
  expect(screen.ready().step).toBeUndefined();
  tell("download");
  expect(screen.ready().step).toBe("download");
  end({ state: "failed", step: "download" });
  await settle();
  expect(screen.ready()).toMatchObject({ making: false });
  expect(screen.ready()).not.toHaveProperty("step");
});

test.each<[string, Made, boolean]>([
  ["a failure", { state: "failed", step: "upload", offline: true }, true],
  ["a busy Google", { state: "busy" }, true],
  ["several sheets", { state: "several", count: 3 }, true],
  ["an ended sign-in", { state: "signedOut" }, false],
  ["another version", { state: "update" }, false],
  [
    "a sheet not as chosen",
    {
      state: "mismatch",
      id: "s1",
      differ: [{ name: "owl_base_currency", sheet: "USD", app: "KRW" }],
    },
    false,
  ],
])(
  "after %s the screen says so, with a retry only where it helps",
  async (_, made, retries) => {
    const create = vi.fn(async () => made);
    const screen = await open("ko-KR", "ko", { create });
    screen.ready().confirm?.();
    await settle();
    expect(screen.ready().unmade).toEqual(made);
    expect(screen.ready().retry !== undefined).toBe(retries);
    // The button comes back; a retry tries the same choice from the start.
    expect(screen.ready().confirm).toBeDefined();
    screen.ready().retry?.();
    expect(create).toHaveBeenCalledTimes(retries ? 2 : 1);
  },
);

test("a try that throws is said as a failure of its step", async () => {
  const screen = await open("ko-KR", "ko", {
    create: async (_, __, step) => {
      step("check");
      throw new Error("raw");
    },
  });
  screen.ready().confirm?.();
  await settle();
  expect(screen.ready().unmade).toEqual({ state: "failed", step: "check" });
});

test("what was said goes with the next pick, and with a sheet made", async () => {
  const create = vi
    .fn<Sheet["create"]>(async () => ({ state: "made", id: "s1" }))
    .mockResolvedValueOnce({ state: "busy" });
  const screen = await open("ko-KR", "ko", { create });
  screen.ready().confirm?.();
  await settle();
  screen.ready().pick("USD" as Base);
  expect(screen.ready()).not.toHaveProperty("unmade");
  screen.ready().confirm?.();
  await settle();
  expect(screen.ready()).not.toHaveProperty("unmade");
});

test("the index is read once", async () => {
  const load = vi.fn(async () => index("KRW"));
  const screen = await open("ko-KR", "ko", { load });
  screen.open();
  expect(load).toHaveBeenCalledOnce();
});

test.each([
  ["no answer", () => Promise.reject(new Error("offline"))],
  ["an empty index", async () => [] as Template[]],
])("%s fails and can be tried again", async (_, first) => {
  const load = vi
    .fn(async () => index("KRW", "USD"))
    .mockImplementationOnce(first);
  const screen = await open("ko-KR", "ko", { load });
  const failed = screen.view();
  expect(failed.state).toBe("failed");
  if (failed.state === "failed") failed.retry();
  expect(screen.touched).toHaveBeenCalled();
  expect(screen.view().state).toBe("loading");
  await settle();
  expect(screen.ready().bases).toEqual(["KRW", "USD"]);
});
