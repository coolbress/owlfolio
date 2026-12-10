// The add-a-trade form on its screen (#176): the state of `tradeForm.ts` held
// while the screen is open, drawn by `TradeFormView`. It writes nothing: the row
// and whether it may be saved are given to the save step (#177).
import { useEffect, useState } from "preact/hooks";
import type { SheetShown } from "./SheetLines";
import { TradeFormView } from "./TradeFormView";
import { todayIn } from "./trade";
import {
  choose,
  edit,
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
}: {
  language: Language;
  lists: FormLists;
  // The time zone the sheet reads, once read: the date starts at the phone's
  // today and moves to the sheet's, unless the person has set it.
  sheetZone?: string | undefined;
}) {
  const [state, set] = useState(() =>
    startForm(todayIn(sheetZone ?? phoneZone(), new Date())),
  );
  useEffect(() => {
    if (sheetZone !== undefined) {
      set((now) => followZone(now, sheetZone, new Date()));
    }
  }, [sheetZone]);
  return (
    <TradeFormView
      language={language}
      lists={lists}
      state={state}
      on={{
        edit: (field, text) => set((now) => edit(now, field, text)),
        leave: (part) => set((now) => leave(now, part)),
        choose: (kind) => set((now) => choose(now, kind)),
        date: (day) => set((now) => setDate(now, day)),
        reverse: (on) => set((now) => reverse(now, on)),
      }}
    />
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
      <TradeForm language={language} lists={lists} sheetZone={sheetZone} />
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
