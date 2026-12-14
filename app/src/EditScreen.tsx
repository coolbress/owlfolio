// The edit screen's content (#179): the add form filled with a trade, or its
// values and why it cannot be edited here. It stays drawn through a read that
// failed, so nothing typed is lost.
import { useState } from "preact/hooks";
import { LeaveAsk, useUnsaved } from "./AddTrade";
import { DeleteLine } from "./DeleteLine";
import { answeredDelete, holdsDelete, pressDelete } from "./deleteForm";
import {
  answeredEdit,
  type Editing,
  isUnsaved,
  keptEdit,
  maySave,
  pressEdit,
} from "./editForm";
import type { Opened } from "./editTrade";
import {
  cannotEdit,
  heldCells,
  leaveWords,
  notSaved,
  yourChanges,
} from "./editWords";
import { SaidLine, SaveLine } from "./SaveLine";
import type { SheetShown } from "./SheetLines";
import { typed } from "./saveForm";
import type { Done } from "./saveTrade";
import { TradeFormView } from "./TradeFormView";
import { kindOf } from "./trade";
import {
  choose,
  edit as editField,
  type FormState,
  leave,
  reverse,
  setDate,
} from "./tradeForm";
import { type FormLists, readLists } from "./tradeLists";
import { type Language, words } from "./words";

// The sheet's lists, with the type the trade opened with among the types: it
// can be kept though the sheet no longer lists it.
function listsFor(sheet: SheetShown, opened: Opened): FormLists {
  const read = sheet.values && readLists(sheet.values);
  const lists = read ?? { kinds: [], accounts: [], currencies: [] };
  const word = String(opened.cells[4] ?? "");
  const kind = kindOf(word);
  return !kind || lists.kinds.some((one) => one.kind === kind)
    ? lists
    : { ...lists, kinds: [...lists.kinds, { kind, word }] };
}

export function EditTrade({
  language,
  sheet,
  edit,
}: {
  language: Language;
  sheet: SheetShown;
  edit: NonNullable<SheetShown["edit"]>;
}) {
  const [now, setNow] = useState<Editing>(edit.start);
  const { opened, yours } = now;
  const { busy, done } = now.saving;
  const lists = listsFor(sheet, opened);
  const set = (change: (form: FormState) => FormState) =>
    setNow((was) => typed(was, change));
  const run = () => {
    const { send, ...pressed } = pressEdit(now, lists.kinds);
    setNow(pressed);
    if (!send) return;
    void edit.save(send).then((got) => setNow((was) => answeredEdit(was, got)));
  };
  const removeIt = () => {
    const { remove, ...pressed } = pressDelete(now);
    setNow(pressed);
    if (!remove) return;
    void edit
      .remove?.(remove)
      .then((got) => setNow((was) => answeredDelete(was, got)));
  };
  const hold = holdsDelete(now);
  useUnsaved(isUnsaved(now), keptEdit(now), sheet.unsaved, hold);
  const open = "draft" in opened;
  // Before a read, as just after a sign-in, the sheet's types are not known.
  const ready = sheet.values !== undefined && maySave(now);
  const word = words[language];
  const ask = leaveWords(language);
  const refusal = done && notSaved(done, language);
  // With no refusal, a trade saved or trouble: the add form's line says it.
  const told = refusal ? undefined : (done as Done | undefined);
  return (
    <>
      {sheet.asking && (
        <LeaveAsk language={language} asking={sheet.asking} ask={ask} />
      )}
      {edit.restored && !done && ready && (
        <p role="status">{word.trade.save.restored}</p>
      )}
      {/* Of the row as it opened: once the sheet's row is another, unsaid. */}
      {edit.said && opened === edit.start.opened && (
        <SaidLine said={edit.said} />
      )}
      {open ? (
        <TradeFormView
          language={language}
          lists={lists}
          state={now.form}
          on={{
            edit: (field, text) => set((form) => editField(form, field, text)),
            leave: (part) => set((form) => leave(form, part)),
            choose: (kind) => set((form) => choose(form, kind)),
            date: (day) => set((form) => setDate(form, day)),
            reverse: (on) => set((form) => reverse(form, on)),
          }}
        />
      ) : (
        <dl class="opened">
          {heldCells(opened.cells, language).map(([name, value]) => (
            <>
              <dt>{name}</dt>
              <dd>{value}</dd>
            </>
          ))}
        </dl>
      )}
      {refusal && (
        <p role="alert" class="problem">
          {refusal}
        </p>
      )}
      {yours && <p role="status">{yourChanges(yours, language)}</p>}
      {open ? (
        <SaveLine
          language={language}
          saving={{ busy, ...(told && { done: told }) }}
          press={run}
          nothing={!ready}
          keep={sheet.keep}
          signIn={sheet.renew}
        />
      ) : (
        <>
          <p role="status">{cannotEdit(opened.blocked, language)}</p>
          {sheet.url && (
            <p>
              <a
                href={sheet.url}
                class="link"
                target="_blank"
                rel="noopener noreferrer"
              >
                {word.homeOpenSheet}
              </a>
            </p>
          )}
        </>
      )}
      {edit.remove && (
        <DeleteLine
          language={language}
          sheet={sheet}
          now={now}
          change={setNow}
          yes={removeIt}
        />
      )}
    </>
  );
}
