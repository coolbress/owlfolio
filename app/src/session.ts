// What this opening of the app knows: the sign-in's token, the language shown
// and the screen. It gives the page what to draw, again after each change.
import google from "../google.json" with { type: "json" };
import { type Browser, type Facts, openFrame, type Screen } from "./frame";
import { chooseLanguage, showLanguage } from "./language";
import {
  type Failure,
  forgetAccount,
  type Leave,
  readAnswer,
  rememberAccount,
  renewSignIn,
  startSignIn,
} from "./signin";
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
};

export function openSession(
  browser: Browser,
  draw: (view: View) => void,
  leave: Leave,
  hasClientId = google.clientId !== "",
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

  function readSignIn(fragment: string) {
    answered = true;
    const answer = readAnswer(fragment);
    if ("failed" in answer) {
      failure = answer.failed;
      return;
    }
    held = answer;
    // A silent answer is for the account already kept. Not awaited: it has no
    // time limit, and only the next sign-in needs it.
    if (!answer.silent) void rememberAccount(answer.token);
  }

  // On opening with no token (#163). Offline, leaving would strand the app on
  // the browser's error page.
  function renew() {
    if (answered || !hasClientId || navigator.onLine === false) return;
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
      go: (to) => frame.go(to),
      choose,
      signOut,
      ...(hasClientId && { signIn }),
      ...(failure && { failure }),
      ...(waiting && { waiting }),
    });
  }

  // Renewal waits for the first screen: until then the history may be stepping
  // back, and leaving would cross that.
  let shown = false;
  const frame = openFrame(browser, facts, readSignIn, (next) => {
    screen = next;
    if (!shown) renew();
    shown = true;
    redraw();
  });

  return { held: () => held };
}
