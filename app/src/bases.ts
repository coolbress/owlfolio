// What the base-currency screen knows (#165). The base is chosen once, when the
// sheet is made, and never changed (#38).
import type { Made, Step } from "./create";
import type { Base } from "./format";
import type { Template } from "./templates";
import type { Language } from "./words";

export type Choice = { base: Base; language: Language; zone: string };

// How the last try ended, when it did not end on Home.
export type Unmade = Exclude<Made, { state: "made" }>;

export type Sheet = {
  // The template index: its bases are the choices.
  load: () => Promise<Template[]>;
  // Makes the sheet (#166). Until then there is none, and the screen says so.
  create?: (choice: Choice) => Promise<void>;
};

export type CurrencyView =
  | { state: "loading" }
  | { state: "failed"; retry: () => void }
  | {
      state: "ready";
      bases: Base[];
      chosen?: Base;
      zone: string;
      making: boolean;
      notReady: boolean;
      // While the sheet is made: the step under way (#166).
      step?: Step;
      // Until the next pick or confirm, with a `retry` when trying again
      // could help.
      unmade?: Unmade;
      retry?: () => void;
      pick: (base: Base) => void;
      // Absent while nothing is chosen or the sheet is being made.
      confirm?: () => void;
    };

const REGIONS: Record<string, string> = { KR: "KRW", US: "USD" };

// The base of the first language's region. A later language's region is not
// taken: the choice cannot be undone, so it is guessed as little as can be.
function regional(bases: Base[]): Base | undefined {
  let region: string | undefined;
  try {
    region = new Intl.Locale(navigator.languages[0] ?? "und").region;
  } catch {
    // A tag such as "ko_KR" or "en-US@posix" is not one: no region.
  }
  return bases.find((base) => base === REGIONS[region ?? ""]);
}

export function openCurrency(
  sheet: Sheet,
  redraw: () => void,
  // The person has done something here: the page must not be left under them.
  touched: () => void,
) {
  let templates: Template[] | undefined;
  let failed = false;
  let loading = false;
  let picked: Base | undefined;
  let making = false;
  let notReady = false;

  // Reads the index, unless it is read or being read.
  function open() {
    if (templates || loading) return;
    loading = true;
    failed = false;
    sheet
      .load()
      .then((list) => {
        if (!list?.length) throw new Error("the template index is empty");
        templates = list;
      })
      .catch(() => {
        failed = true;
      })
      .finally(() => {
        loading = false;
        redraw();
      });
  }

  function retry() {
    touched();
    open();
    redraw();
  }

  function pick(base: Base) {
    if (making) return;
    picked = base;
    touched();
    redraw();
  }

  function confirm(choice: Choice) {
    if (making) return;
    touched();
    if (!sheet.create) {
      notReady = true;
      return redraw();
    }
    making = true;
    redraw();
    // Why it failed is #166's to say; here the button comes back.
    sheet.create(choice).catch(() => {
      making = false;
      redraw();
    });
  }

  function view(language: Language): CurrencyView {
    if (failed) return { state: "failed", retry };
    if (!templates) return { state: "loading" };
    const bases = templates
      .filter((t) => t.lang === language)
      .map((t) => t.base);
    // A base picked in one language's list may not be in another's.
    const chosen = bases.find((base) => base === picked) ?? regional(bases);
    const zone = Intl.DateTimeFormat().resolvedOptions().timeZone;
    return {
      state: "ready",
      bases,
      zone,
      making,
      notReady,
      pick,
      ...(chosen && { chosen }),
      ...(chosen &&
        !making && {
          confirm: () => confirm({ base: chosen, language, zone }),
        }),
    };
  }

  return { open, view };
}
