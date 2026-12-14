// The add-a-trade form's save button and what the last save answered (#177).
// The sheet's sentence about the saved row is shown as the sheet wrote it: a
// problem for code 1, a note for code 2, plain on a sheet without the codes.
import type { Saving } from "./saveForm";
import { type Done, type Said, spoken } from "./saveTrade";
import { type Language, words } from "./words";

export const SaidLine = ({ said }: { said: Said }) => (
  <p
    role={said.level === "problem" ? "alert" : "status"}
    class={{ problem: "problem", note: "quiet", plain: undefined }[said.level]}
  >
    {said.text}
  </p>
);

function Answer({ language, done }: { language: Language; done: Done }) {
  const word = words[language];
  const say = word.trade.save;
  if (done.state === "saved") {
    const { said } = done;
    return (
      <>
        <p role="status">
          {say.saved}
          {done.unchecked && ` ${say.unchecked}`}
        </p>
        {said && <SaidLine said={said} />}
      </>
    );
  }
  // Every other answer (a lost, unreachable or failed write, a sheet of
  // another version) is one sentence: nothing of the trade is known saved.
  const sentence =
    done.state === "notPlaced"
      ? say.notPlaced
      : done.state === "kept"
        ? say.kept
        : done.state === "again" && done.why === "signedOut"
          ? say.signedOut
          : done.state === "again" && done.why === "busy"
            ? word.busy
            : say.failed;
  return (
    <p role="alert" class="problem">
      {sentence}
    </p>
  );
}

export function SaveLine({
  language,
  saving,
  press,
  nothing,
  keep,
  signIn,
}: {
  language: Language;
  saving: Saving;
  press: () => void;
  // There is nothing to save: the button cannot be pressed (#179).
  nothing?: boolean;
  // Signs in again, the form's input kept (#177).
  signIn?: (() => void) | undefined;
  // Leaves the form with the trade as saved; without it, nothing offers to.
  keep?: (() => void) | undefined;
}) {
  const say = words[language].trade.save;
  const { done, busy } = saving;
  // The sheet spoke of the saved trade: it is saved again with the form's
  // values, changing that row, or kept as it is.
  const fixOrKeep = spoken(done);
  // Refused for sign-in: trying again would only be refused again.
  const refused = done?.state === "again" && done.why === "signedOut";
  return (
    <>
      {done && <Answer language={language} done={done} />}
      <div class="save">
        <button
          type="button"
          class="button-primary"
          disabled={busy || (refused ? !signIn : nothing)}
          aria-busy={busy || undefined}
          onClick={refused ? signIn : press}
        >
          {refused
            ? say.signIn
            : fixOrKeep
              ? say.fix
              : done && done.state !== "saved"
                ? say.retry
                : say.save}
        </button>
        {fixOrKeep && keep && (
          <>
            {" "}
            <button type="button" disabled={busy} onClick={keep}>
              {say.keep}
            </button>
          </>
        )}
      </div>
    </>
  );
}
