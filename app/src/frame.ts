// Which screen shows when (#161). A screen fills its own content and calls
// `go`; the choice of screen and what "back" does are here only.
import contract from "../contract.json" with { type: "json" };

export type Screen =
  | "start"
  | "currency"
  | "home"
  | "add"
  | "trades"
  | "settings"
  | "version";

export type Facts = {
  signedIn: boolean;
  // The contract version of the sheet the app knows; none while it knows none.
  sheetVersion?: number;
};

// Each screen's address is `#/` and its name: Pages cannot send an unknown path
// to the first page, and a hash works offline.
const OPEN_SHEET: readonly Screen[] = ["home", "add", "trades", "settings"];

function screenFor(facts: Facts, hash: string): Screen {
  if (!facts.signedIn) return "start";
  if (facts.sheetVersion === undefined) return "currency";
  if (facts.sheetVersion !== contract.version) return "version";
  return OPEN_SHEET.find((screen) => hash === `#/${screen}`) ?? "home";
}

// The parts of `window` used here.
export type Browser = {
  location: { readonly hash: string };
  history: Pick<History, "state" | "pushState" | "replaceState" | "go">;
  addEventListener: (type: "popstate", listener: () => void) => void;
};

export function openFrame(
  browser: Browser,
  facts: () => Facts,
  // Given the address's fragment when Google's answer is in it (#162).
  readSignIn: (fragment: string) => void,
  show: (screen: Screen) => void,
) {
  const { history, location } = browser;

  // How many of the app's own steps are behind the one shown. Kept in the
  // history entry, so a reload does not forget it.
  const depth = () => (history.state as { depth?: number } | null)?.depth ?? 0;

  function put(screen: Screen, steps: number, how: "push" | "replace") {
    history[`${how}State`]({ depth: steps }, "", `#/${screen}`);
  }

  // Shows the screen the facts and the address give, and corrects the address.
  function refresh() {
    const screen = screenFor(facts(), location.hash);
    put(screen, depth(), "replace");
    show(screen);
  }

  function go(to: Screen) {
    const from = screenFor(facts(), location.hash);
    if (to === from) return;
    // Home is the bottom of the history, so "back" there leaves the app.
    if (to === "home" && depth() > 0) return history.go(-depth());
    // Trades and Settings take each other's place, one step above Home.
    const swap = to !== "add" && from !== "home";
    put(to, swap ? depth() : depth() + 1, swap ? "replace" : "push");
    show(screenFor(facts(), location.hash));
  }

  const fragment = location.hash.slice(1);
  if (/^(access_token|error)=/.test(fragment)) {
    readSignIn(fragment);
    put("home", depth(), "replace"); // the token leaves the address at once
  }
  // Opened by another screen's address: Home goes underneath it first.
  const first = screenFor(facts(), location.hash);
  if (
    history.state === null &&
    first !== "home" &&
    OPEN_SHEET.includes(first)
  ) {
    put("home", 0, "replace");
    put(first, 1, "push");
  }
  browser.addEventListener("popstate", refresh);
  refresh();

  return { go, refresh };
}
