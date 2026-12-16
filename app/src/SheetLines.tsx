// What the app says of the open sheet (#164). Decided 2026-12-08: the words,
// and that they sit under the heading.
import type { DeleteDone, Deletion } from "./deleteTrade";
import type { FormKept } from "./draftKept";
import type { Editing } from "./editForm";
import type { openMissing } from "./missing";
import type { PriceKept } from "./priceKept";
import type { SheetView } from "./reading";
import type { Edit, EditDone } from "./saveEdit";
import type { Done, Said } from "./saveTrade";
import type { Value } from "./sheets";
import type { Unsplit } from "./trades";
import type { PriceSave } from "./typedPrice";
import { type Language, words } from "./words";
import type { ZoneAsk } from "./zone";

// Asked once when the sheet's time zone is not the phone's (#167): the sheet
// is changed only on "Change".
export function ZoneQuestion({
  language,
  ask,
}: {
  language: Language;
  ask: ZoneAsk;
}) {
  const word = words[language];
  return (
    <>
      <p role="status">{word.zoneAsk(ask.sheet, ask.device)}</p>
      {ask.unset && (
        <p role="alert" class="problem">
          {ask.unset.sheet === undefined
            ? word.zoneFailed
            : word.zoneStays(ask.unset.sheet)}
        </p>
      )}
      <button type="button" disabled={ask.working} onClick={ask.change}>
        {word.zoneChange}
      </button>{" "}
      <button type="button" disabled={ask.working} onClick={ask.keep}>
        {word.zoneKeep}
      </button>
    </>
  );
}

// A trade's row saved to the sheet, `earlier` the ID a troubled save gave (#177).
export type Save = (row: readonly Value[], earlier?: string) => Promise<Done>;

// What is known of the sheet, with a way to read it again and, once there is a
// sheet, the address that opens it and the save of a new trade.
export type SheetShown = SheetView & {
  retry: () => void;
  url?: string;
  save?: Save;
  // Opens the trade on this row of the trades read, over Trades (#179).
  open?: (index: number) => void;
  // On the edit screen: the form as it starts, the sheet's sentence about the
  // row opened, `restored` when the form is input kept over a sign-in, and its
  // save and its delete (#180).
  edit?: {
    start: Editing;
    said?: Said;
    restored?: true;
    save: (edit: Edit) => Promise<EditDone>;
    remove?: (deletion: Deletion) => Promise<DeleteDone>;
  };
  // Leaves a form for where it was opened, saying saved: a trade the sheet
  // spoke of, kept as it is (#177).
  keep?: () => void;
  // Told by a form whether leaving would lose input (#177), and
  // how to read that input, to keep it over a sign-in; a form given with
  // nothing to lose is kept too, for its delete (#180).
  unsaved?: (has: boolean, form?: () => FormKept) => void;
  // Signs in again, the form's input kept (#177); absent with no client ID.
  renew?: () => void;
  // Input kept over a sign-in, for the form to start from.
  restored?: FormKept;
  // A "back" off that input was undone: leave and discard it, or stay.
  asking?: { leave: () => void; stay: () => void };
  // Saved trades the sheet no longer holds, each asked about (#177).
  missing?: Pick<ReturnType<typeof openMissing>, "list" | "add" | "drop">;
  // Saves a holding's typed price, then reads the sheet again (#174).
  price?: PriceSave;
  // Told by Home's price field the text typed and not saved, if any, to keep
  // it over a sign-in; and the one kept, given back on Home once (#375).
  typed?: (kept: PriceKept | undefined) => void;
  restoredPrice?: PriceKept;
  // Copies the last split could not give a new ID, with their sheet rows (#373).
  unsplit?: readonly Unsplit[];
  // The rates Google gave could not be kept in the sheet by the last read (#175).
  ratesFailed?: true;
};

// The "other version" screen: both numbers, and what to do.
export function OtherVersion({
  language,
  other,
}: {
  language: Language;
  other: NonNullable<SheetShown["other"]>;
}) {
  const word = words[language];
  if (other.sheet === undefined) return <p>{word.noVersion}</p>;
  return (
    <>
      <p>{word.versions(other.sheet, other.app)}</p>
      <p>{other.sheet > other.app ? word.newer : word.older}</p>
    </>
  );
}

// Why the last read gave nothing new, with what can be done about it. The
// last values stay on the screen.
export function SheetLines({
  language,
  sheet,
  signIn,
  byButton,
}: {
  language: Language;
  sheet: SheetShown;
  // The screen says "just refreshed" itself, by its own button (Home's top row).
  byButton?: true;
  // Absent while the app has no client ID: the button cannot be pressed.
  signIn?: (() => void) | undefined;
}) {
  const word = words[language];
  const retry = (
    <button
      type="button"
      disabled={sheet.pulling}
      aria-busy={sheet.pulling}
      onClick={sheet.retry}
    >
      {word.retry}
    </button>
  );
  switch (sheet.problem) {
    case "busy":
      return (
        <p role="alert" class="problem">
          {word.busy} {retry}
        </p>
      );
    case "failed":
      return (
        <p role="alert" class="problem">
          {word.readFailed} {retry}
        </p>
      );
    // A 403 or 404: trying again does not help.
    case "unreachable":
      return (
        <p role="alert" class="problem">
          {word.unreachable}
        </p>
      );
    case "signedOut":
      return (
        <p role="alert" class="problem">
          {word.again}{" "}
          <button type="button" disabled={!signIn} onClick={signIn}>
            {word.signIn}
          </button>
        </p>
      );
  }
  const showJust = sheet.just && !byButton;
  if (showJust || sheet.ratesFailed) {
    return (
      <>
        {showJust && (
          <p role="status" class="quiet">
            {word.just}
          </p>
        )}
        {sheet.ratesFailed && (
          <p role="status" class="quiet">
            {word.ratesFailed}
          </p>
        )}
      </>
    );
  }
  return null;
}
