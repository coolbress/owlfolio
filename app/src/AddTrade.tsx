// The add-a-trade form on its screen (#176): the state of `tradeForm.ts` held
// while the screen is open, drawn by `TradeFormView`, with the save button
// under it (#177): the row goes to the sheet's save step.
import { useEffect, useState } from "preact/hooks";
import { SaveLine } from "./SaveLine";
import type { Save, SheetShown } from "./SheetLines";
import { answered, idle, press, type Saver, typed } from "./saveForm";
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

export function TradeForm({
  language,
  lists,
  sheetZone,
  save,
  keep,
}: {
  language: Language;
  lists: FormLists;
  // The time zone the sheet reads, once read: the date starts at the phone's
  // today and moves to the sheet's, unless the person has set it.
  sheetZone?: string | undefined;
  // Without it, no save button: nothing can write yet.
  save?: Save | undefined;
  keep?: (() => void) | undefined;
}) {
  const [now, setNow] = useState<Saver>(() => ({
    form: startForm(todayIn(sheetZone ?? phoneZone(), new Date())),
    saving: idle,
  }));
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
    const pressed = press(now, lists.kinds);
    setNow({ form: pressed.form, saving: pressed.saving });
    if (!pressed.row) return;
    void save(pressed.row, pressed.saving.earlier).then((done) =>
      setNow((was) => answered(was, done)),
    );
  };
  return (
    <>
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
  // sheet's own lines say what failed.
  if (sheet.problem) return null;
  const lists = sheet.values && readLists(sheet.values);
  if (lists) {
    return (
      <TradeForm
        language={language}
        lists={lists}
        sheetZone={sheetZone}
        save={sheet.save}
        keep={sheet.keep}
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
