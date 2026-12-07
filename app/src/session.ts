// What this opening of the app knows: the sign-in's token, the language shown
// and the screen. It gives the page what to draw, again after each change.
import google from "../google.json" with { type: "json" };
import { type CurrencyView, openCurrency, type Sheet } from "./bases";
import { type Browser, type Facts, openFrame, type Screen } from "./frame";
import { chooseLanguage, showLanguage } from "./language";
import {
  arrivedBack,
  type Failure,
  forgetAccount,
  type Leave,
  readAnswer,
  rememberAccount,
  renewSignIn,
  startSignIn,
  stepBack,
} from "./signin";
import { loadTemplates } from "./templates";
import type { Language } from "./words";

export type View = {
  language: Language;
  screen: Screen;
  go: (to: Screen) => void;
  choose: (language: Language) => void;
  // Absent while the app has no client ID: the button cannot be pressed.
  signIn?: () => void;
  signOut: () => void;
  // Why the last sign-in gave no token.
  failure?: Failure;
  // Away asking Google silently: there is nothing to press.
  waiting?: true;
  // On the base-currency screen only.
  currency?: CurrencyView;
};

type Shown = (type: "pageshow", listener: (e: PageShown) => void) => void;
type PageShown = { persisted: boolean };

export function openSession(
  browser: Browser & { addEventListener: Shown },
  draw: (view: View) => void,
  leave: Leave,
  hasClientId = google.clientId !== "",
  sheet: Sheet = { load: () => loadTemplates(import.meta.env.BASE_URL) },
) {
  let language = showLanguage();
  let screen: Screen = "start";
  let failure: Failure | undefined;
  // The token and when it ends, in memory only: a reload forgets them.
  let held: { token: string; expiresAt: number } | undefined;
  const facts = (): Facts => ({ signedIn: held !== undefined });

  // Whether this opening is Google's answer, and whether it left to renew.
  let answered = false;
  let waiting = false;
  // The person has gone to another screen since opening.
  let moved = false;
  const currency = openCurrency(sheet, redraw, () => {
    moved = true;
  });

  function readSignIn(fragment: string) {
    answered = true;
    const answer = readAnswer(fragment);
    if ("failed" in answer) {
      failure = answer.failed;
      return;
    }
    held = answer;
    // A silent answer is for the account already kept.
    if (answer.silent) return;
    // Not awaited: it has no time limit, and the screen does not wait for it.
    // With the address kept, the phone's back is cleared of Google's pages.
    void rememberAccount(answer.token).then((kept) => {
      if (kept && !moved) stepBack(frame.toFirst);
    });
  }

  // With no token (#163). Offline, leaving would strand the app on the browser's
  // error page.
  function renew() {
    if (!hasClientId || navigator.onLine === false) return;
    const renewal = renewSignIn(leave);
    waiting = renewal === "leaving";
    if (renewal === "tried") failure = "again";
  }

  function signIn() {
    if (startSignIn(leave)) return;
    failure = "failed";
    redraw();
  }

  function signOut() {
    held = undefined;
    failure = undefined;
    forgetAccount();
    frame.refresh();
  }

  function choose(choice: Language) {
    language = chooseLanguage(choice);
    redraw();
  }

  function redraw() {
    draw({
      language,
      screen,
      go: (to) => {
        moved = true;
        frame.go(to);
      },
      choose,
      signOut,
      ...(hasClientId && { signIn }),
      ...(failure && { failure }),
      ...(waiting && { waiting }),
      ...(screen === "currency" && { currency: currency.view(language) }),
    });
  }

  // Renewal waits for the first screen: until then the history may be stepping
  // back, and leaving would cross that.
  let shown = false;
  const frame = openFrame(browser, facts, readSignIn, (next) => {
    screen = next;
    if (!shown && !answered) {
      arrivedBack(); // a page loaded anew there renews just below
      renew();
    }
    shown = true;
    // Not while leaving to renew: this page is going.
    if (next === "currency" && !waiting) currency.open();
    redraw();
  });

  // A step back may bring the old page back as it was: nothing opens again.
  browser.addEventListener("pageshow", ({ persisted }) => {
    if (!persisted || !arrivedBack()) return;
    failure = undefined;
    renew();
    redraw();
  });

  return { held: () => held };
}
