// The edit form's delete (#180), at the foot of the screen. Decided 2026-12-13:
// its button is apart from Save, in the ordinary button's colour; the question
// takes the button's place, with the focus on "Cancel".
import { useEffect, useRef } from "preact/hooks";
import { askDelete, cancelDelete, mayDelete } from "./deleteForm";
import { askWords, deleteWords, notDeleted } from "./deleteWords";
import type { Editing } from "./editForm";
import type { SheetShown } from "./SheetLines";
import { listedTrade } from "./trades";
import { type Language, words } from "./words";

function Question({
  language,
  text,
  yes,
  cancel,
}: {
  language: Language;
  text: string;
  yes: () => void;
  cancel: () => void;
}) {
  const say = deleteWords[language];
  const safe = useRef<HTMLButtonElement>(null);
  useEffect(() => safe.current?.focus(), []);
  return (
    <p role="alert" class="problem">
      {text}{" "}
      <span class="pair">
        <button type="button" onClick={yes}>
          {say.yes}
        </button>{" "}
        <button ref={safe} type="button" onClick={cancel}>
          {say.cancel}
        </button>
      </span>
    </p>
  );
}

export function DeleteLine({
  language,
  sheet,
  now,
  change,
  yes,
}: {
  language: Language;
  sheet: SheetShown;
  now: Editing;
  change: (to: (was: Editing) => Editing) => void;
  // Deletes the trade.
  yes: () => void;
}) {
  const say = deleteWords[language];
  const { asking, done } = now.deleting ?? {};
  const refusal = done && notDeleted(done, language);
  const signedOut = done?.state === "again" && done.why === "signedOut";
  const deleted = done?.state === "deleted";
  return (
    <div class="delete">
      {refusal && (
        <p role="alert" class="problem">
          {refusal}
          {signedOut && sheet.renew && (
            <>
              {" "}
              <button type="button" onClick={sheet.renew}>
                {words[language].trade.save.signIn}
              </button>
            </>
          )}
        </p>
      )}
      {/* Seen only when the form could not be left. */}
      {deleted && <p role="status">{say.deleted}</p>}
      {asking ? (
        <Question
          language={language}
          text={askWords(
            listedTrade(sheet.values ?? {}, now.opened.cells, language),
            language,
          )}
          yes={yes}
          cancel={() => change(cancelDelete)}
        />
      ) : (
        "draft" in now.opened &&
        !deleted && (
          <button
            type="button"
            disabled={!mayDelete(now)}
            onClick={() => change(askDelete)}
          >
            {say.button}
          </button>
        )
      )}
    </div>
  );
}
