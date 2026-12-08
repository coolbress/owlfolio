// The app's one rule for Google's "too many requests" (#164): every Sheets
// request goes through `send`, writes too (#168). Nothing else handles a 429.

export type Clock = {
  sleep: (ms: number) => Promise<void>;
  // In [0, 1).
  random: () => number;
};

export const realClock: Clock = {
  sleep: (ms) => new Promise((done) => setTimeout(done, ms)),
  random: Math.random,
};

export type Fetch = (url: string, init: RequestInit) => Promise<Response>;

const TRIES = 5;

// Google is still answering "too many requests" after every try.
export class Busy extends Error {}

// Sends one request; after a 429 waits 2^n s plus up to 1 s, n from 0, and sends
// it again, at most 5 times in all: waits of about 1, 2, 4 and 8 s.
export async function send(
  fetcher: Fetch,
  url: string,
  init: RequestInit,
  clock: Clock = realClock,
): Promise<Response> {
  for (let n = 0; ; n++) {
    const response = await fetcher(url, init);
    if (response.status !== 429) return response;
    if (n + 1 === TRIES) throw new Busy();
    await clock.sleep(2 ** n * 1000 + clock.random() * 1000);
  }
}
