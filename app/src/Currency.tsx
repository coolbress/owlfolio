import type { CurrencyView } from "./bases";
import { currencyName, currencySign } from "./format";
import { type Language, words } from "./words";

export function Currency({
  language,
  view,
}: {
  language: Language;
  view: CurrencyView;
}) {
  const word = words[language];
  if (view.state === "loading") return null;
  if (view.state === "failed") {
    return (
      <>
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
      {view.notReady && <p role="status">{word.notReady}</p>}
    </>
  );
}
