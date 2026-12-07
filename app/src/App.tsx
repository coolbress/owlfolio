import type { Screen } from "./frame";
import { type Language, words } from "./words";

// Drawn on a 24 grid, in the colour of the text beside them.
const ICONS = {
  home: "M3 11l9-8 9 8M5 10v10h14V10M10 20v-6h4v6",
  trades: "M8 6h13M8 12h13M8 18h13M3 6h1M3 12h1M3 18h1",
  settings:
    "M12 5a7 7 0 1 0 0 14 7 7 0 1 0 0-14M12 9a3 3 0 1 0 0 6 3 3 0 1 0 0-6" +
    "M12 2v3M12 19v3M2 12h3M19 12h3M5 5l2 2M17 17l2 2M5 19l2-2M17 7l2-2",
  add: "M12 5v14M5 12h14",
};

const BAR = ["home", "trades", "settings"] as const;

function Icon({ name }: { name: keyof typeof ICONS }) {
  return (
    <svg viewBox="0 0 24 24" aria-hidden="true">
      <path d={ICONS[name]} />
    </svg>
  );
}

// The screens are placeholders: each later ticket fills its own.
export function App({
  language,
  screen,
  go,
  preview,
  update,
}: {
  language: Language;
  screen: Screen;
  go: (to: Screen) => void;
  // Temporary, until sign-in (#162): opens Home as if a sheet were there.
  preview: () => void;
  // Given when a new version waits; calling it takes that version.
  update?: () => void;
}) {
  const word = words[language];
  return (
    <>
      <main>
        <h1>{word[screen === "start" ? "name" : screen]}</h1>
        {update && (
          <p role="status">
            {word.updateReady}{" "}
            <button type="button" onClick={update}>
              {word.update}
            </button>
          </p>
        )}
        {screen === "start" && (
          <button type="button" onClick={preview}>
            {word.preview}
          </button>
        )}
      </main>
      {(screen === "home" || screen === "trades") && (
        <button
          type="button"
          class="add"
          aria-label={word.add}
          onClick={() => go("add")}
        >
          <Icon name="add" />
        </button>
      )}
      {BAR.some((tab) => tab === screen) && (
        <nav>
          {BAR.map((tab) => (
            <button
              key={tab}
              type="button"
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
