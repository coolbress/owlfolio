// The add-a-trade form on its screen (#176): the state of `tradeForm.ts` held
// while the screen is open, drawn by `TradeFormView`, with the save button
// under it (#177): the row goes to the sheet's save step.
import { useEffect, useRef, useState } from "preact/hooks";
import { type FormKept, isKept } from "./draftKept";
import { SaveLine } from "./SaveLine";
import type { Save, SheetShown } from "./SheetLines";
import {
  answered,
  idle,
  press,
  type Saver,
  send,
  typed,
  unsaved,
} from "./saveForm";
import { TradeFormView } from "./TradeFormView";
import { todayIn } from "./trade";
import {
  choose,
  edit,
  type FormState,
  followZone,
  leave,
  reverse,
  setDate,
  startForm,
} from "./tradeForm";
import { type FormLists, readLists } from "./tradeLists";
import { type Language, words } from "./words";

const phoneZone = () => Intl.DateTimeFormat().resolvedOptions().timeZone;

// Decided 2026-12-10: above the form, and focus on staying, which brings it
// into view wherever the form was scrolled.
export function LeaveAsk({
  language,
  asking,
  ask,
}: {
  language: Language;
  asking: NonNullable<SheetShown["asking"]>;
  // The question; the add form's unless given.
  ask?: string;
}) {
  const say = words[language].trade.save;
  const stay = useRef<HTMLButtonElement>(null);
  useEffect(() => stay.current?.focus(), []);
  return (
    <p role="alert" class="problem">
      {ask ?? say.leave}{" "}
      <button type="button" onClick={asking.leave}>
        {say.discard}
      </button>{" "}
      <button ref={stay} type="button" onClick={asking.stay}>
        {say.stay}
      </button>
    </p>
  );
}

// Input a leave would lose: the app's "back" asks (frame.ts), and a reload or a
// closed tab is asked by the browser, in its own words. `kept` is the input as
// it stands, for the session to keep over a sign-in.
export function useUnsaved(
  has: boolean,
  kept: FormKept,
  tell: SheetShown["unsaved"] | undefined,
  // Kept over a sign-in though leaving would lose no input (#180).
  hold = false,
) {
  // The session's callback is new on each draw: only a change of `has` or `hold` tells.
  const teller = useRef(tell);
  teller.current = tell;
  const current = useRef(kept);
  current.current = kept;
  useEffect(() => {
    const form = () => current.current;
    teller.current?.(has, has || hold ? form : undefined);
    if (!has) return () => teller.current?.(false);
    // Kept as it stands for a sign-in, leaving loses nothing: not asked.
    const ask = (event: Event) => {
      if (!isKept(current.current)) event.preventDefault();
    };
    addEventListener("beforeunload", ask);
    return () => {
      removeEventListener("beforeunload", ask);
      teller.current?.(false);
    };
  }, [has, hold]);
}

export function TradeForm({
  language,
  lists,
  sheetZone,
  save,
  keep,
  unsaved: tell,
  asking,
  renew,
  restored,
}: {
  renew?: (() => void) | undefined;
  // Input kept over a sign-in (#177): the form starts from it.
  restored?: FormKept | undefined;
  unsaved?: SheetShown["unsaved"] | undefined;
  asking?: SheetShown["asking"] | undefined;
  language: Language;
  lists: FormLists;
  // The time zone the sheet reads, once read: the date starts at the phone's
  // today and moves to the sheet's, unless the person has set it.
  sheetZone?: string | undefined;
  // Without it, no save button: nothing can write yet.
  save?: Save | undefined;
  keep?: (() => void) | undefined;
}) {
  const [now, setNow] = useState<Saver>(() => {
    const today = todayIn(sheetZone ?? phoneZone(), new Date());
    const { earlier, ...form }: FormKept = restored ?? startForm(today);
    return {
      form: { ...form, notes: {} },
      saving: { ...idle, ...(earlier && { earlier }) },
    };
  });
  // The person's edits: none while a save runs (`typed`).
  const set = (change: (form: FormState) => FormState) =>
    setNow((was) => typed(was, change));
  useEffect(() => {
    if (sheetZone !== undefined) {
      setNow((was) => ({
        ...was,
        form: followZone(was.form, sheetZone, new Date()),
      }));
    }
  }, [sheetZone]);
  // The press is worked out on the state drawn; the writer refuses a second
  // save while one runs, should two presses come before the next draw.
  const run = () => {
    if (!save) return;
    const { row, ...pressed } = press(now, lists.kinds);
    setNow(pressed);
    if (!row) return;
    void send(save, row, pressed.saving.earlier).then((done) =>
      setNow((was) => answered(was, done)),
    );
  };
  useUnsaved(unsaved(now), { ...now.form, earlier: now.saving.earlier }, tell);
  return (
    <>
      {asking && <LeaveAsk language={language} asking={asking} />}
      {restored && !now.saving.done && !now.saving.busy && (
        <p role="status">{words[language].trade.save.restored}</p>
      )}
      <TradeFormView
        language={language}
        lists={lists}
        state={now.form}
        on={{
          edit: (field, text) => set((form) => edit(form, field, text)),
          leave: (part) => set((form) => leave(form, part)),
          choose: (kind) => set((form) => choose(form, kind)),
          date: (day) => set((form) => setDate(form, day)),
          reverse: (on) => set((form) => reverse(form, on)),
        }}
      />
      {save && (
        <SaveLine
          language={language}
          saving={now.saving}
          press={run}
          keep={keep}
          signIn={renew}
        />
      )}
    </>
  );
}

// The add-a-trade screen's content. With no read of the sheet there is nothing
// yet, and a failed read is said by the sheet's own lines. A sheet that was read
// but lists no type the app knows gets no form, as the form needs the sheet's
// own type word (decided 2026-12-10): the could-not-read line and its retry.
export function AddTrade({
  language,
  sheet,
  sheetZone,
}: {
  language: Language;
  sheet: SheetShown;
  sheetZone?: string | undefined;
}) {
  // A read that failed on top of earlier values draws no form either: the
  // sheet's own lines say what failed. Not a 401 (#177): the form keeps every
  // field, and a sign-in keeps them over the trip to Google.
  if (sheet.problem && sheet.problem !== "signedOut") return null;
  const lists = sheet.values && readLists(sheet.values);
  if (lists) {
    return (
      <TradeForm
        language={language}
        lists={lists}
        sheetZone={sheetZone}
        save={sheet.save}
        keep={sheet.keep}
        unsaved={sheet.unsaved}
        asking={sheet.asking}
        renew={sheet.renew}
        restored={sheet.restored}
      />
    );
  }
  if (!sheet.values) return null;
  const word = words[language];
  return (
    <p role="alert" class="problem">
      {word.readFailed}{" "}
      <button
        type="button"
        disabled={sheet.pulling}
        aria-busy={sheet.pulling}
        onClick={sheet.retry}
      >
        {word.retry}
      </button>
    </p>
  );
}
