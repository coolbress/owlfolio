// Sign-in with Google by a whole-page redirect, implicit flow (#3, #162).
import address from "../address.json" with { type: "json" };
import google from "../google.json" with { type: "json" };

const AUTHORISE = "https://accounts.google.com/o/oauth2/v2/auth";
const SCOPE = "https://www.googleapis.com/auth/drive.file";
const STATE = "owlfolio.signin.state";
const ABOUT =
  "https://www.googleapis.com/drive/v3/about?fields=user(emailAddress)";
const ACCOUNT = "owlfolio.account";

// Set while a silent request has had no good answer, in this opening of the app
// only (#163).
const SILENT = "owlfolio.signin.silent";

// "going" from the step back after a tapped sign-in until the app is there, then
// "went" until a silent answer is good: if the renewal there fails, sign-ins are
// left where they are until one is, or the person could never get past it. Kept
// in local storage: a page Chrome brings back as it was reads session storage as
// it was too, and would not see this.
const BACK = "owlfolio.signin.back";

// Why there is no token, for the start screen's sentence.
export type Failure = "cancelled" | "failed" | "again";
export type Answer =
  | { token: string; expiresAt: number; silent?: true }
  | { failed: Failure };
// `replace` leaves no history entry behind.
export type Leave = (url: string, by: "assign" | "replace") => void;

// Leaves the page for Google, keeping a random state for the answer to match.
// With a hint it asks silently: Google answers without showing a screen.
// False when the state cannot be kept: no answer could then be accepted.
export function startSignIn(leave: Leave, hint?: string): boolean {
  const state = crypto.randomUUID();
  try {
    localStorage.setItem(STATE, state);
    if (hint) sessionStorage.setItem(SILENT, "1");
    else sessionStorage.removeItem(SILENT);
  } catch {
    return false;
  }
  const asked = new URLSearchParams({
    client_id: google.clientId,
    redirect_uri: address.origin + address.path,
    response_type: "token",
    scope: SCOPE,
    state,
    ...(hint && { prompt: "none", login_hint: hint }),
  });
  leave(`${AUTHORISE}?${asked}`, hint ? "replace" : "assign");
  return true;
}

// Asks for a new token without a tap, for the account last signed in. Once: until
// a good answer it says "tried", so an error or a closed window never loops.
export function renewSignIn(leave: Leave): "leaving" | "tried" | "none" {
  let hint: string | null;
  try {
    hint = localStorage.getItem(ACCOUNT);
    if (!hint) return "none";
    if (sessionStorage.getItem(SILENT)) return "tried";
  } catch {
    return "none";
  }
  return startSignIn(leave, hint) ? "leaving" : "none";
}

// Steps back, by `go`, to renew there. The token in hand does not survive it.
export function stepBack(go: () => boolean): void {
  try {
    if (localStorage.getItem(BACK)) return;
    localStorage.setItem(BACK, "going");
    if (!go()) localStorage.removeItem(BACK);
  } catch {
    // Storage is blocked: stay signed in where it is.
  }
}

// Whether this showing of a page is the arrival of a step back, told once.
export function arrivedBack(): boolean {
  try {
    if (localStorage.getItem(BACK) !== "going") return false;
    localStorage.setItem(BACK, "went");
    return true;
  } catch {
    return false;
  }
}

function askedSilently(): boolean {
  try {
    return sessionStorage.getItem(SILENT) !== null;
  } catch {
    return false;
  }
}

// The state kept for the sign-in under way, given out once.
function takeState(): string | null {
  try {
    const state = localStorage.getItem(STATE);
    localStorage.removeItem(STATE);
    return state;
  } catch {
    return null;
  }
}

// Reads Google's answer from the address's fragment. The token is returned, not
// stored: the caller holds it in memory only. An error carries no token, so it
// is read whatever its state.
export function readAnswer(fragment: string): Answer {
  const given = new URLSearchParams(fragment);
  const state = takeState();
  // Whatever went wrong with a silent request, the person has one thing to do.
  const silent = askedSilently();
  const error = given.get("error");
  if (error !== null) {
    if (silent) return { failed: "again" };
    return { failed: error === "access_denied" ? "cancelled" : "failed" };
  }
  const token = given.get("access_token");
  const seconds = Number(given.get("expires_in"));
  if (!state || given.get("state") !== state || !token || !(seconds > 0)) {
    return { failed: silent ? "again" : "failed" };
  }
  const answer = { token, expiresAt: Date.now() + seconds * 1000 };
  if (!silent) return answer;
  sessionStorage.removeItem(SILENT);
  localStorage.removeItem(BACK);
  return { ...answer, silent };
}

// The address kept at the last sign-in, for Settings to show.
export function keptAccount(): string | undefined {
  try {
    return localStorage.getItem(ACCOUNT) ?? undefined;
  } catch {
    return undefined;
  }
}

// Counts sign-outs: an address read after one is not kept.
let forgotten = 0;

// Sign-out's part on this phone. With no address nothing renews by itself.
export function forgetAccount(): void {
  forgotten += 1;
  try {
    localStorage.removeItem(ACCOUNT);
  } catch {
    // Storage is blocked: nothing was kept.
  }
}

// Keeps the signed-in address on this phone, the hint for silent sign-in (#163).
// The last one is dropped first, so a failure here never leaves another
// account's address; the sign-in itself stands either way. True when kept.
export async function rememberAccount(token: string): Promise<boolean> {
  const asked = forgotten;
  try {
    localStorage.removeItem(ACCOUNT);
    const response = await fetch(ABOUT, {
      headers: { Authorization: `Bearer ${token}` },
    });
    if (!response.ok) return false;
    const about = (await response.json()) as {
      user?: { emailAddress?: string };
    };
    const email = about.user?.emailAddress;
    if (!email || asked !== forgotten) return false;
    localStorage.setItem(ACCOUNT, email);
    return true;
  } catch {
    // No hint: the next sign-in asks which account.
    return false;
  }
}
