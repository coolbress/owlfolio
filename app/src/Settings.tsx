// Settings (#181): the app's own language, the account, the open sheet's link
// and its two fixed facts, the saved-rates switch, the notice, and the
// versions. The switch is the one thing here written to the sheet. Decided
// 2026-12-06: goal, contribution and per-code settings stay in the sheet; the
// base currency and the sheet's language can not change, so they are lines
// with no control.
import contract from "../contract.json" with { type: "json" };
import type { RatesView } from "./rateSwitch";
import type { SheetShown } from "./SheetLines";
import { type Language, words } from "./words";

// Each language in its own name, in this order, after "follow the device".
const LANGUAGES = ["ko", "en"] as const;

function line(values: NonNullable<SheetShown["values"]>, name: string) {
  const got = values[name];
  const cell = got === undefined || got === "missing" ? undefined : got[0]?.[0];
  return cell;
}

export function Settings({
  language,
  choice,
  choose,
  account,
  signOut,
  sheet,
  rates,
  build,
}: {
  language: Language;
  // The language the person chose; absent while the app follows the device.
  choice?: Language | undefined;
  // `null` goes back to following the device.
  choose: (choice: Language | null) => void;
  // The signed-in address kept on this phone, if any.
  account?: string | undefined;
  signOut: () => void;
  sheet?: Pick<SheetShown, "url" | "values"> | undefined;
  // The saved-rates switch; absent until the sheet has been read.
  rates?: RatesView | undefined;
  // The commit this build was made from.
  build: string;
}) {
  const word = words[language];
  const values = sheet?.values;
  const base = values && line(values, "owl_base_currency");
  const sheetLanguage = values && line(values, "owl_language");
  const sheetVersion = values && line(values, "owl_contract_version");
  return (
    <>
      <section>
        <h2 class="band">{word.settingsLanguage}</h2>
        <div class="languages">
          <button
            type="button"
            aria-pressed={choice === undefined}
            onClick={() => choose(null)}
          >
            {word.settingsFollow}
          </button>
          {LANGUAGES.map((each) => (
            <button
              key={each}
              type="button"
              lang={each}
              aria-pressed={choice === each}
              onClick={() => choose(each)}
            >
              {words[each].languageName}
            </button>
          ))}
        </div>
      </section>
      <section>
        <h2 class="band">{word.settingsAccount}</h2>
        {account && <p>{account}</p>}
        <button type="button" onClick={signOut}>
          {word.signOut}
        </button>
      </section>
      {sheet && (
        <section>
          <h2 class="band">{word.find}</h2>
          {sheet.url && (
            <p>
              <a
                href={sheet.url}
                class="link"
                target="_blank"
                rel="noopener noreferrer"
              >
                {word.homeOpenSheet}
              </a>
            </p>
          )}
          {typeof base === "string" && (
            <p>
              {word.currency}: {base}
            </p>
          )}
          {(sheetLanguage === "ko" || sheetLanguage === "en") && (
            <p>
              {word.settingsSheetLanguage}: {words[sheetLanguage].languageName}
            </p>
          )}
        </section>
      )}
      {rates && (
        <section>
          <h2 class="band">{word.settingsRates}</h2>
          <p>{word.settingsRatesLine}</p>
          <button
            type="button"
            role="switch"
            aria-checked={rates.on}
            disabled={rates.missing === true}
            onClick={() => rates.set(!rates.on)}
          >
            {rates.on ? word.settingsRatesOn : word.settingsRatesOff}
          </button>
          {rates.missing && <p class="quiet">{word.settingsRatesMissing}</p>}
          {rates.said === "failed" && (
            <p role="status">{word.settingsRatesFailed}</p>
          )}
          {rates.said === "changed" && (
            <p role="status">{word.settingsRatesChanged}</p>
          )}
        </section>
      )}
      <p class="quiet">{word.homeNotice}</p>
      <p class="quiet">
        {word.settingsBuild}: {build}
        <br />
        {word.settingsVersions(
          contract.version,
          typeof sheetVersion === "number" ? sheetVersion : undefined,
        )}
      </p>
    </>
  );
}
