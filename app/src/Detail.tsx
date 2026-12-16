// The screens Home's section rows open (#505): a back control, a title and, for
// now, what Home already says of that section. Each screen's own content is its
// own piece of #505.
import { useEffect } from "preact/hooks";
import { ClassBar } from "./ClassBar";
import { GainsScreen } from "./GainsScreen";
import { Holdings } from "./HoldingList";
import { Warnings } from "./Home";
import type { Home as HomeFigures } from "./homeFigures";
import type { SheetShown } from "./SheetLines";
import { type Language, words } from "./words";

export const DETAILS = ["holdings", "gains", "watch"] as const;
export type DetailScreen = (typeof DETAILS)[number];

export const isDetail = (screen: string): screen is DetailScreen =>
  (DETAILS as readonly string[]).includes(screen);

export function DetailHead({
  language,
  screen,
  count,
  back,
}: {
  language: Language;
  screen: DetailScreen;
  // How many codes are held, beside the holdings screen's title.
  count?: number | undefined;
  back: () => void;
}) {
  const word = words[language];
  // It opens at its top, wherever Home was scrolled to.
  useEffect(() => {
    scrollTo(0, 0);
  }, []);
  return (
    <div class="detail-head">
      <button type="button" class="back" aria-label={word.back} onClick={back}>
        <svg viewBox="0 0 24 24" aria-hidden="true">
          <path d="M15 5l-7 7 7 7" />
        </svg>
      </button>
      <h1>
        {word[screen]}
        {!!count && <span class="count"> {count}</span>}
      </h1>
    </div>
  );
}

export function Detail({
  language,
  screen,
  figures,
  sheet,
}: {
  language: Language;
  screen: DetailScreen;
  figures: HomeFigures;
  sheet: SheetShown;
}) {
  if (figures.empty) return null;
  const { warns } = figures.rows;
  const data = figures.warnings.filter((s) => s === figures.dataWarning);
  return (
    <>
      <Warnings sentences={data} />
      {screen === "holdings" && (
        <>
          {!!figures.rows.classes?.length && (
            <ClassBar language={language} classes={figures.rows.classes} />
          )}
          <Holdings
            table
            language={language}
            base={figures.base}
            holdings={figures.holdings}
            save={sheet.price}
            typed={sheet.typed}
          />
        </>
      )}
      {screen === "gains" && (
        <GainsScreen language={language} figures={figures} />
      )}
      {screen === "watch" && (
        <>
          {warns !== undefined && <p>{words[language].rowWarns(warns)}</p>}
          <Warnings
            sentences={figures.warnings.filter(
              (s) => s !== figures.dataWarning,
            )}
          />
        </>
      )}
    </>
  );
}
