import type { CurrencyView, Unmade } from "./bases";
import { currencyName, currencySign } from "./format";
import type { Value } from "./sheets";
import { type Language, words } from "./words";

export function Currency({
  language,
  view,
  binned,
  signIn,
}: {
  language: Language;
  view: CurrencyView;
  // The sheet this phone remembered is in Drive's bin (#328): said first,
  // before the offer of a new one.
  binned?: true | undefined;
  // Absent while the app has no client ID: the button cannot be pressed.
  signIn?: (() => void) | undefined;
}) {
  const word = words[language];
  if (view.state === "loading") return null;
  const bin = binned && <p>{word.binned}</p>;
  if (view.state === "failed") {
    return (
      <>
        {bin}
        <p role="alert">{word.noList}</p>
        <button type="button" onClick={view.retry}>
          {word.retry}
        </button>
      </>
    );
  }
  // The sentence would be false once either of the two is offered.
  const without = !view.bases.some((base) => /^(EUR|JPY)$/.test(base));
  return (
    <>
      {bin}
      <p>{word.ask}</p>
      <p>{word.forever}</p>
      {without && <p class="quiet">{word.noEuroYen}</p>}
      <div class="bases">
        {view.bases.map((base) => (
          <button
            key={base}
            type="button"
            aria-pressed={base === view.chosen}
            disabled={view.making}
            onClick={() => view.pick(base)}
          >
            <b aria-hidden="true">{currencySign(base, language)}</b>
            <span>{currencyName(base, language)}</span>
            <small>{base}</small>
          </button>
        ))}
      </div>
      <p>{word.sheetLanguage}</p>
      <p>
        {word.timeZone}: {view.zone}
      </p>
      <button
        type="button"
        class="confirm"
        disabled={!view.confirm}
        onClick={view.confirm}
      >
        {word.createSheet}
      </button>
      {view.step && (
        <p role="status" class="making">
          {word.making[view.step]}
        </p>
      )}
      {view.unmade && (
        <p role="alert" class="problem">
          {said(view.unmade, language)}
          {view.retry && (
            <>
              {" "}
              <button type="button" onClick={view.retry}>
                {word.retry}
              </button>
            </>
          )}
          {view.unmade.state === "signedOut" && (
            <>
              {" "}
              <button type="button" disabled={!signIn} onClick={signIn}>
                {word.signIn}
              </button>
            </>
          )}
        </p>
      )}
    </>
  );
}

// What the screen says of a try that did not end on Home. Decided 2026-12-08.
function said(unmade: Unmade, language: Language): string {
  const word = words[language];
  // A cell's value as said: an empty cell as such, a language by its name.
  const shown = (value: Value) =>
    value === null || value === "" ? word.empty : String(value);
  const languageName = (value: Value) =>
    value === "ko" || value === "en" ? words[value].languageName : shown(value);
  switch (unmade.state) {
    case "failed":
      return unmade.offline ? word.noConnection : word.unmade[unmade.step];
    case "zone":
      return word.zoneNotSet(unmade.sheet);
    case "busy":
      return word.busy;
    case "signedOut":
      return word.again;
    case "update":
      return word.updateApp;
    case "several":
      return word.several(unmade.count);
    case "mismatch": {
      const lines = unmade.differ.map(({ name, sheet, app }) => {
        if (name === "owl_language") {
          return word.otherLanguage(languageName(sheet), languageName(app));
        }
        if (name === "owl_base_currency") {
          return word.otherBase(shown(sheet), shown(app));
        }
        // A sheet with no version: its sentence says it was not changed.
        if (typeof sheet !== "number") return word.noVersion;
        return word.versions(sheet, Number(app));
      });
      if (!lines.includes(word.noVersion)) lines.push(word.unchanged);
      return lines.join(" ");
    }
  }
}
