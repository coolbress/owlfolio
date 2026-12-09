// What the base-currency screen knows (#165). The base is chosen once, when the
// sheet is made, and never changed (#38).
import type { Made, Step } from "./create";
import type { Base } from "./format";
import type { Template } from "./templates";
import type { Language } from "./words";

export type Choice = { base: Base; language: Language; zone: string };

export type Sheet = {
  // The template index: its bases are the choices.
  load: () => Promise<Template[]>;
  // Makes the sheet, or opens the one made before (#166), telling each step.
  create: (
    choice: Choice,
    templates: readonly Template[],
    step: (step: Step) => void,
  ) => Promise<Made>;
};

// How the last try ended, when it did not end on Home.
export type Unmade = Exclude<Made, { state: "made" }>;

export type CurrencyView =
  | { state: "loading" }
  | { state: "failed"; retry: () => void }
  | {
      state: "ready";
      bases: Base[];
      chosen?: Base;
      zone: string;
      making: boolean;
      // While the sheet is made: the step under way.
      step?: Step;
      // Until the next pick or confirm. With a `retry` when trying again
      // could help.
      unmade?: Unmade;
      retry?: () => void;
      pick: (base: Base) => void;
      // Absent while nothing is chosen or the sheet is being made.
      confirm?: () => void;
    };

// Trying again helps after these; not after another version, or a sheet
// that is not what was chosen. A sign-in that ended asks for a sign-in.
const RETRY: readonly Unmade["state"][] = ["failed", "busy", "several", "zone"];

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
  let step: Step | undefined;
  let unmade: Unmade | undefined;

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
    // What was said of the last try was said of another choice.
    unmade = undefined;
    touched();
    redraw();
  }

  // One try at a time: a second tap while one runs does nothing.
  function confirm(choice: Choice) {
    if (making || !templates) return;
    touched();
    making = true;
    step = undefined;
    unmade = undefined;
    redraw();
    sheet
      .create(choice, templates, (next) => {
        step = next;
        redraw();
      })
      .then(
        (made) => {
          if (made.state !== "made") unmade = made;
        },
        // `makeSheet` gives a state for every failure; this is in case.
        () => {
          unmade = { state: "failed", step: step ?? "find" };
        },
      )
      .finally(() => {
        making = false;
        step = undefined;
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
    const again = chosen && (() => confirm({ base: chosen, language, zone }));
    return {
      state: "ready",
      bases,
      zone,
      making,
      pick,
      ...(step && { step }),
      ...(unmade && { unmade }),
      ...(chosen && { chosen }),
      ...(again && !making && { confirm: again }),
      ...(again && unmade && RETRY.includes(unmade.state) && { retry: again }),
    };
  }

  return { open, view };
}
