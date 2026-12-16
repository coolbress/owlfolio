import { AddTrade } from "./AddTrade";
import { BUILD } from "./build";
import { Currency } from "./Currency";
import { DETAILS, Detail, DetailHead, isDetail } from "./Detail";
import { deleteWords } from "./deleteWords";
import { EditTrade } from "./EditScreen";
import { Home, ReadAgain } from "./Home";
import { homeRead, readHome } from "./homeFigures";
import { MissingTrades } from "./MissingTrades";
import { Settings } from "./Settings";
import { SharedIds } from "./SharedIds";
import { SheetFinder } from "./SheetFinder";
import { OtherVersion, SheetLines, ZoneQuestion } from "./SheetLines";
import type { View } from "./session";
import { TradeList } from "./TradeList";
import { words } from "./words";

// Drawn on a 24 grid, in the colour of the text beside them.
const ICONS = {
  home: "M3 11l9-8 9 8M5 10v10h14V10M10 20v-6h4v6",
  trades: "M8 6h13M8 12h13M8 18h13M3 6h1M3 12h1M3 18h1",
  settings:
    "M12 5a7 7 0 1 0 0 14 7 7 0 1 0 0-14M12 9a3 3 0 1 0 0 6 3 3 0 1 0 0-6" +
    "M12 2v3M12 19v3M2 12h3M19 12h3M5 5l2 2M17 17l2 2M5 19l2-2M17 7l2-2",
  add: "M12 5v14M5 12h14",
};

// The bottom bar: Home, Add trade in the middle, Trades; settings are behind
// the gear at the top (#502). Both are on these screens.
const BAR = ["home", "add", "trades"] as const;
const WITH_BAR: readonly string[] = ["home", "trades", "settings"];
// The screens of an open sheet: its lines are said under their heading.
const OPEN_SHEET: readonly string[] = [
  "home",
  "add",
  "trades",
  "edit",
  "settings",
  ...DETAILS,
];

function Icon({ name }: { name: keyof typeof ICONS }) {
  return (
    <svg viewBox="0 0 24 24" aria-hidden="true">
      <path d={ICONS[name]} />
    </svg>
  );
}

// The start screen's choice, in this order, each named in its own language.
const LANGUAGES = ["ko", "en"] as const;

// But for the start screen, placeholders: each later ticket fills its own.
export function App({
  language,
  screen,
  go,
  choose,
  choice,
  account,
  rates,
  signIn,
  signOut,
  failure,
  waiting,
  currency,
  binned,
  find,
  sheet,
  zone,
  sheetZone,
  saved,
  deleted,
  erased,
  update,
}: View & {
  // Given when a new version waits; calling it takes that version.
  update?: () => void;
}) {
  const word = words[language];
  if (waiting) {
    return (
      <main>
        <h1>{word.name}</h1>
      </main>
    );
  }
  return (
    <>
      {WITH_BAR.includes(screen) && (
        <header class="top">
          <span class="logo">
            owl<b>folio</b>
          </span>
          {screen === "home" && sheet?.values && homeRead(sheet.values) && (
            <ReadAgain language={language} sheet={sheet} />
          )}
          <button
            type="button"
            class="gear"
            aria-label={word.settings}
            aria-current={screen === "settings" ? "page" : undefined}
            onClick={() => go("settings")}
          >
            <Icon name="settings" />
          </button>
        </header>
      )}
      <main
        class={
          screen === "home" ? "home" : isDetail(screen) ? "detail" : undefined
        }
      >
        {/* A detail screen has its title beside the back control (#505). */}
        {isDetail(screen) ? (
          <DetailHead
            key={screen}
            language={language}
            screen={screen}
            count={
              screen === "holdings" && sheet?.values && homeRead(sheet.values)
                ? readHome(sheet.values).rows.held
                : undefined
            }
            back={() => go("home")}
          />
        ) : (
          <h1>{word[screen === "start" ? "name" : screen]}</h1>
        )}
        {/* The screen a saved (#177) or deleted (#180) trade's form returned to. */}
        {(saved || deleted) && (
          <p role="status" class="saved">
            {saved ? word.trade.save.saved : deleteWords[language].deleted}
          </p>
        )}
        {erased !== undefined && (
          <p role="alert" class="saved">
            {deleteWords[language].moved(erased)}
          </p>
        )}
        {update && (
          <p role="status">
            {word.updateReady}{" "}
            <button type="button" onClick={update}>
              {word.update}
            </button>
          </p>
        )}
        {screen === "start" && (
          <>
            <div class="languages">
              {LANGUAGES.map((choice) => (
                <button
                  key={choice}
                  type="button"
                  lang={choice}
                  aria-pressed={choice === language}
                  onClick={() => choose(choice)}
                >
                  {words[choice].languageName}
                </button>
              ))}
            </div>
            {failure && <p role="alert">{word[failure]}</p>}
            <button
              type="button"
              class="button-primary"
              disabled={!signIn}
              onClick={signIn}
            >
              {word.signIn}
            </button>
          </>
        )}
        {screen === "version" && sheet?.other && (
          <OtherVersion language={language} other={sheet.other} />
        )}
        {OPEN_SHEET.includes(screen) && sheet && (
          <SheetLines
            language={language}
            sheet={sheet}
            signIn={signIn}
            {...(screen === "home" && { byButton: true as const })}
          />
        )}
        {OPEN_SHEET.includes(screen) && sheet && (
          <MissingTrades language={language} sheet={sheet} />
        )}
        {OPEN_SHEET.includes(screen) && sheet?.values && (
          <SharedIds
            language={language}
            values={sheet.values}
            {...(sheet.unsplit && { unsplit: sheet.unsplit })}
          />
        )}
        {screen === "home" && sheet?.values && homeRead(sheet.values) && (
          <Home
            language={language}
            figures={readHome(sheet.values)}
            sheet={sheet}
            go={go}
          />
        )}
        {isDetail(screen) && sheet?.values && homeRead(sheet.values) && (
          <Detail
            language={language}
            screen={screen}
            figures={readHome(sheet.values)}
            sheet={sheet}
          />
        )}
        {(screen === "trades" || screen === "edit") && sheet?.values && (
          <TradeList
            language={language}
            values={sheet.values}
            add={() => go("add")}
            open={sheet.open}
            hidden={screen === "edit"}
          />
        )}
        {screen === "add" && sheet && (
          <AddTrade language={language} sheet={sheet} sheetZone={sheetZone} />
        )}
        {screen === "edit" && sheet?.edit && (
          <EditTrade language={language} sheet={sheet} edit={sheet.edit} />
        )}
        {OPEN_SHEET.includes(screen) && zone && (
          <ZoneQuestion language={language} ask={zone} />
        )}
        {screen === "find" && find && (
          <SheetFinder language={language} view={find} signIn={signIn} />
        )}
        {screen === "currency" && currency && (
          <Currency
            language={language}
            view={currency}
            binned={binned}
            signIn={signIn}
          />
        )}
        {screen === "settings" && (
          <Settings
            language={language}
            choice={choice}
            choose={choose}
            account={account}
            signOut={signOut}
            sheet={sheet}
            rates={rates}
            build={BUILD}
          />
        )}
      </main>
      {(WITH_BAR.includes(screen) || isDetail(screen)) && (
        <nav>
          {BAR.map((tab) => (
            <button
              key={tab}
              type="button"
              {...(tab === "add" && { class: "bar-add" })}
              aria-current={tab === screen ? "page" : undefined}
              onClick={() => go(tab)}
            >
              <Icon name={tab} />
              {word[tab]}
            </button>
          ))}
        </nav>
      )}
    </>
  );
}
