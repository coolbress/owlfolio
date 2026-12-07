// What this opening of the app knows: the sign-in's token, the language shown
// and the screen. It gives the page what to draw, again after each change.
import google from "../google.json" with { type: "json" };
import { type Browser, type Facts, openFrame, type Screen } from "./frame";
import { chooseLanguage, showLanguage } from "./language";
import {
  type Failure,
  readAnswer,
  rememberAccount,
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
  // Why the last sign-in gave no token.
  failure?: Failure;
};

export function openSession(
  browser: Browser,
  draw: (view: View) => void,
  leave: (url: string) => void,
  hasClientId = google.clientId !== "",
) {
  let language = showLanguage();
  let screen: Screen = "start";
  let failure: Failure | undefined;
  // The token and when it ends, in memory only: a reload forgets them.
  let held: { token: string; expiresAt: number } | undefined;
  const facts = (): Facts => ({ signedIn: held !== undefined });

  function readSignIn(fragment: string) {
    const answer = readAnswer(fragment);
    if ("failed" in answer) {
      failure = answer.failed;
      return;
    }
    held = answer;
    // Not awaited: it has no time limit, and only the next sign-in needs it.
    void rememberAccount(answer.token);
  }

  function signIn() {
    if (startSignIn(leave)) return;
    failure = "failed";
    redraw();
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
      ...(hasClientId && { signIn }),
      ...(failure && { failure }),
    });
  }

  const frame = openFrame(browser, facts, readSignIn, (next) => {
    screen = next;
    redraw();
  });

  return { held: () => held };
}
