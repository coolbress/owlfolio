// What the session gives the page and takes from its surroundings: the
// `View` it draws, the page's events, and the `SheetFile` it opens. Moved
// out of session.ts as they were; session.ts still exports `View` and
// `SheetFile` for its callers.
import type { CurrencyView } from "./bases";
import type { Found } from "./find";
import type { Screen } from "./frame";
import type { RatesView } from "./rateSwitch";
import type { FindView } from "./SheetFinder";
import type { SheetShown } from "./SheetLines";
import type { Writer } from "./saveTrade";
import type { Read } from "./sheets";
import type { Failure } from "./signin";
import type { Language } from "./words";
import type { openWriter } from "./write";
import type { ZoneAsk } from "./zone";

export type View = {
  language: Language;
  screen: Screen;
  go: (to: Screen) => void;
  // `null` goes back to following the device (#181).
  choose: (language: Language | null) => void;
  // The language chosen on this phone; absent while it follows the device.
  choice?: Language;
  // The signed-in address kept on this phone, for Settings.
  account?: string;
  // The saved-rates switch, as the sheet holds it; absent until the sheet's
  // read has it, and while the sheet cannot be written (#181).
  rates?: RatesView;
  // Absent while the app has no client ID: the button cannot be pressed.
  signIn?: () => void;
  signOut: () => void;
  // Why the last sign-in gave no token.
  failure?: Failure;
  // Away asking Google silently: there is nothing to press.
  waiting?: true;
  // On the base-currency screen only.
  currency?: CurrencyView;
  // There too, when the sheet this phone remembered is in Drive's bin (#328).
  binned?: true;
  // What the app knows of the open sheet (#164), with a way to read it again.
  sheet?: SheetShown;
  // On the find screen only (#184).
  find?: FindView;
  // The question about the sheet's time zone, while one is open (#167).
  zone?: ZoneAsk;
  // The time zone the sheet reads, once read (#176): its "today" is the day the
  // add-a-trade form starts on.
  sheetZone?: string;
  // On the screen a saved trade's form returned to, until the next (#177).
  saved?: true;
  // The same for a trade deleted (#180).
  deleted?: true;
  // The sheet row where a delete left running may have erased another trade.
  erased?: number;
};

export type Shown = (
  type: "pageshow",
  listener: (e: PageShown) => void,
) => void;
type PageShown = { persisted: boolean };
// The page's document, told when the app comes back into view.
export type Shows = {
  visibilityState: string;
  addEventListener: (type: "visibilitychange", listener: () => void) => void;
};

// The spreadsheet the app opens, and how it is read. With `find`, `id` is the
// remembered sheet, opened only once `find` says so (#184); without it, `id`
// is opened as it is.
export type SheetFile = {
  id: () => string | undefined;
  find?: (
    kept: string | undefined,
    token: () => string | undefined,
  ) => Promise<Found>;
  open?: (
    id: string,
    token: () => string | undefined,
  ) => {
    read: (names: readonly string[]) => Promise<Read>;
  };
  // How a new trade is written (#177): write.ts' writer unless given. A retry
  // that finds its first write finds and edits it too; `check` is the one a
  // few seconds after a save; `fillIds` gives trades typed by hand their IDs
  // (#170) and `splitIds` a copied row its own (#171), and without them none
  // is given; `price` writes a typed price (#174), and without it Home shows
  // no price field; `empty` deletes a trade (#180).
  write?: (
    id: string,
    token: () => string | undefined,
  ) => Writer &
    Pick<ReturnType<typeof openWriter>, "check"> &
    Partial<
      Pick<
        ReturnType<typeof openWriter>,
        "empty" | "fillIds" | "splitIds" | "price" | "rates" | "update"
      >
    >;
};
