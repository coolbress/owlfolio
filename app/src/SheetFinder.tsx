// The screen shown while the app looks for the person's sheet, and where they
// pick one of several (#184): each by its name and when it last changed.
import type { Listed } from "./drive";
import type { Found } from "./find";
import { formatTime } from "./format";
import { type Language, words } from "./words";

// What the screen shows: the search under way, the sheets to pick from, an
// ended sign-in, or why the search gave nothing, with a way to try again.
export type FindView =
  | { state: "finding" }
  | { state: "pick"; sheets: Listed[]; pick: (id: string) => void }
  | { state: "signedOut" }
  | (Extract<Found, { state: "busy" | "failed" }> & { retry: () => void });

export function SheetFinder({
  language,
  view,
  signIn,
}: {
  language: Language;
  view: FindView;
  // Absent while the app has no client ID: the button cannot be pressed.
  signIn?: (() => void) | undefined;
}) {
  const word = words[language];
  if (view.state === "finding") {
    return <p role="status">{word.finding}</p>;
  }
  if (view.state === "pick") {
    return (
      <>
        <p>{word.pickAsk}</p>
        <div class="sheets">
          {view.sheets.map(({ id, name, changed }) => {
            const at = Date.parse(changed);
            return (
              <button key={id} type="button" onClick={() => view.pick(id)}>
                <span>{name}</span>
                {/* With its date even when today's: the sheets are told
                    apart by it. */}
                {!Number.isNaN(at) && (
                  <small>{word.changedAt(formatTime(at, 0))}</small>
                )}
              </button>
            );
          })}
        </div>
      </>
    );
  }
  if (view.state === "signedOut") {
    return (
      <p role="alert" class="problem">
        {word.again}{" "}
        <button type="button" disabled={!signIn} onClick={signIn}>
          {word.signIn}
        </button>
      </p>
    );
  }
  const why =
    view.state === "busy"
      ? word.busy
      : view.offline
        ? word.findOffline
        : word.unmade.find;
  return (
    <p role="alert" class="problem">
      {why}{" "}
      <button type="button" onClick={view.retry}>
        {word.retry}
      </button>
    </p>
  );
}
