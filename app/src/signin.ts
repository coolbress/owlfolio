// Sign-in with Google by a whole-page redirect, implicit flow (#3, #162).
import address from "../address.json" with { type: "json" };
import google from "../google.json" with { type: "json" };

const AUTHORISE = "https://accounts.google.com/o/oauth2/v2/auth";
const SCOPE = "https://www.googleapis.com/auth/drive.file";
const STATE = "owlfolio.signin.state";
const ABOUT =
  "https://www.googleapis.com/drive/v3/about?fields=user(emailAddress)";
const ACCOUNT = "owlfolio.account";

// Why there is no token, for the start screen's sentence.
export type Failure = "cancelled" | "failed";
export type Answer = { token: string; expiresAt: number } | { failed: Failure };

// Leaves the page for Google, keeping a random state for the answer to match.
// False when the state cannot be kept: no answer could then be accepted.
export function startSignIn(leave: (url: string) => void): boolean {
  const state = crypto.randomUUID();
  try {
    localStorage.setItem(STATE, state);
  } catch {
    return false;
  }
  const asked = new URLSearchParams({
    client_id: google.clientId,
    redirect_uri: address.origin + address.path,
    response_type: "token",
    scope: SCOPE,
    state,
  });
  leave(`${AUTHORISE}?${asked}`);
  return true;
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
  const error = given.get("error");
  if (error !== null) {
    return { failed: error === "access_denied" ? "cancelled" : "failed" };
  }
  const token = given.get("access_token");
  const seconds = Number(given.get("expires_in"));
  if (!state || given.get("state") !== state || !token || !(seconds > 0)) {
    return { failed: "failed" };
  }
  return { token, expiresAt: Date.now() + seconds * 1000 };
}

// Keeps the signed-in address on this phone, the hint for silent sign-in (#163).
// The last one is dropped first, so a failure here never leaves another
// account's address; the sign-in itself stands either way.
export async function rememberAccount(token: string): Promise<void> {
  try {
    localStorage.removeItem(ACCOUNT);
    const response = await fetch(ABOUT, {
      headers: { Authorization: `Bearer ${token}` },
    });
    if (!response.ok) return;
    const about = (await response.json()) as {
      user?: { emailAddress?: string };
    };
    const email = about.user?.emailAddress;
    if (email) localStorage.setItem(ACCOUNT, email);
  } catch {
    // No hint: the next sign-in asks which account.
  }
}
