// Which screen shows when (#161). A screen fills its own content and calls
// `go`; the choice of screen and what "back" does are here only.
import contract from "../contract.json" with { type: "json" };

export type Screen =
  | "start"
  | "currency"
  // Looking for the person's sheet, or asking which of several (#184).
  | "find"
  | "home"
  | "add"
  | "trades"
  // A trade opened from Trades (#179).
  | "edit"
  | "settings"
  // Opened from Home's section rows (#505).
  | "holdings"
  | "gains"
  | "watch"
  | "version";

export type Facts = {
  signedIn: boolean;
  // The contract version of the sheet the app knows; none while it knows no
  // sheet; `null` for a sheet that has no version (#164).
  sheetVersion?: number | null;
  // With no sheet open: whether one may still be found in Drive (#184).
  finding?: boolean;
  // A trade is open to be edited (#179): without one its screen is Trades.
  editing?: boolean;
};

// Each screen's address is `#/` and its name: Pages cannot send an unknown path
// to the first page, and a hash works offline.
const OPEN_SHEET: readonly Screen[] = [
  "home",
  "add",
  "trades",
  "edit",
  "settings",
  "holdings",
  "gains",
  "watch",
];
// The screens over another, left for it by "back" and by a save.
const FORMS: readonly (Screen | undefined)[] = ["add", "edit"];

function screenFor(facts: Facts, hash: string): Screen {
  if (!facts.signedIn) return "start";
  if (facts.sheetVersion === undefined) {
    return facts.finding ? "find" : "currency";
  }
  if (facts.sheetVersion !== contract.version) return "version";
  const asked = OPEN_SHEET.find((screen) => hash === `#/${screen}`) ?? "home";
  return asked === "edit" && !facts.editing ? "trades" : asked;
}

// Where in the tab's history the app began, for this opening of it (#163).
const FIRST = "owlfolio.history.first";

// The parts of `window` used here.
export type Browser = {
  location: { readonly hash: string };
  history: Pick<
    History,
    "state" | "length" | "pushState" | "replaceState" | "go"
  >;
  addEventListener: (type: "popstate", listener: () => void) => void;
};

export function openFrame(
  browser: Browser,
  facts: () => Facts,
  // Given the address's fragment when Google's answer is in it (#162).
  readSignIn: (fragment: string) => void,
  show: (screen: Screen) => void,
  // A form holds input a leave would lose (#177, #179): the phone's
  // "back" off it steps forward again, nothing shown, and asks.
  hold?: { unsaved: () => boolean; ask: () => void },
) {
  const { history, location } = browser;
  // The screen last shown; the step taken next is the app's own, not the
  // person's "back"; the step forward that undid a "back" is under way.
  let shownLast: Screen | undefined;
  let shownDepth = 0;
  let own = false;
  let undoing = false;
  const step = (steps: number) => {
    own = true;
    history.go(steps);
  };
  const showing = (screen: Screen) => {
    shownLast = screen;
    shownDepth = depth();
    show(screen);
  };

  // How many of the app's own steps are behind the one shown. Kept in the
  // history entry, so a reload does not forget it.
  const depth = () => (history.state as { depth?: number } | null)?.depth ?? 0;

  function put(screen: Screen, steps: number, how: "push" | "replace") {
    history[`${how}State`]({ depth: steps }, "", `#/${screen}`);
  }

  const current = () => screenFor(facts(), location.hash);

  // Shows the screen the facts and the address give, and corrects the address.
  function refresh() {
    const screen = current();
    // With no open sheet there is nothing to go back to: drop the steps first.
    if (depth() > 0 && !OPEN_SHEET.includes(screen)) {
      return step(-depth()); // `popstate` comes here again
    }
    // "Forward" to a trade left, no longer open: back to the Trades under it.
    if (depth() > 1 && screen === "trades" && location.hash === "#/edit") {
      return step(-1);
    }
    put(screen, depth(), "replace");
    showing(screen);
  }

  // Asked for while the history had to step back first.
  let next: Screen | undefined;

  function popped() {
    // An address changed by hand has no depth: the browser put a new entry on
    // the one shown, or, for the address shown, the same entry without it.
    if (history.state === null) {
      const same = location.hash === `#/${shownLast}`;
      put(current(), same ? shownDepth : shownDepth + 1, "replace");
    }
    const mine = own;
    own = false;
    if (undoing) {
      undoing = false;
      return hold?.ask();
    }
    if (
      !mine &&
      FORMS.includes(shownLast) &&
      current() !== shownLast &&
      hold?.unsaved()
    ) {
      undoing = true;
      return history.go(shownDepth - depth()); // `popstate` comes here again
    }
    refresh();
    const to = next;
    next = undefined;
    if (to) go(to);
  }

  function go(to: Screen) {
    const from = current();
    if (to === from) return;
    // Home is the bottom of the history, so "back" there leaves the app.
    if (to === "home" && depth() > 0) return step(-depth());
    // A form over Trades: leave it first, or Trades stays behind `to`.
    if (FORMS.includes(from) && depth() > 1) {
      next = to;
      return step(-1);
    }
    // Trades and Settings take each other's place, one step above Home.
    const swap = !FORMS.includes(to) && from !== "home";
    put(to, swap ? depth() : depth() + 1, swap ? "replace" : "push");
    showing(current());
  }

  // Off a form to the screen it was opened from (#177): the step "back" would
  // take. From any other screen, or with a step under way, nothing; false when
  // nothing was done.
  function leaveForm(): boolean {
    if (own || !FORMS.includes(current()) || depth() === 0) return false;
    step(-1);
    return true;
  }

  // From the page a sign-in came back to, the last in the history, to where the
  // app began: Google's pages are then ahead of "back", not behind it. False
  // when that place is not known.
  function toFirst(): boolean {
    let first: string | null;
    try {
      first = sessionStorage.getItem(FIRST);
    } catch {
      return false;
    }
    const steps = history.length - 1 - Number(first);
    if (first === null || steps <= 0) return false;
    step(-steps);
    return true;
  }

  const fragment = location.hash.slice(1);
  // Google's answer may put `state` first.
  const answered = /(^|&)(access_token|error)=/.test(fragment);
  // A new entry that is no answer is the last one, so its place is known. An
  // answer's is not: a silent one replaces an entry with others ahead of it.
  if (!answered && history.state === null) {
    try {
      sessionStorage.setItem(FIRST, String(history.length - 1));
    } catch {
      // Not known: nothing steps back.
    }
  }
  if (answered) {
    readSignIn(fragment);
    put("home", depth(), "replace"); // the token leaves the address at once
  }
  // Opened by another screen's address: Home goes underneath it first.
  const first = current();
  if (
    history.state === null &&
    first !== "home" &&
    OPEN_SHEET.includes(first)
  ) {
    put("home", 0, "replace");
    put(first, 1, "push");
  }
  browser.addEventListener("popstate", popped);
  refresh();

  return { go, leaveForm, refresh, toFirst };
}
