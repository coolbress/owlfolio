// The add-a-trade form, drawn from its state (#176). Decided 2026-12-10: the
// type first, then the date, the account, the type's own fields and the note;
// labels are the sheet's column names; the type is a native select and the date
// a native date input; an account and a currency are text fields with the
// sheet's list under them as buttons that fill the field. The form has no
// button: saving is another ticket's (#177).
import type { Kind, Part } from "./trade";
import {
  dayFromText,
  type FormState,
  type Note,
  type Typed,
  textFromDay,
} from "./tradeForm";
import type { FormLists } from "./tradeLists";
import { labelOf, problemText, type TradeWords } from "./tradeWords";
import { type Language, words } from "./words";

// What the screen does with what the person does.
export type Handlers = {
  edit: (field: Typed, text: string) => void;
  leave: (part: Part) => void;
  choose: (kind: Kind | undefined) => void;
  date: (day: number | undefined) => void;
};

// Under a field once it was left: what is wrong with it.
function Under({
  id,
  say,
  kind,
  part,
  note,
}: {
  id: string;
  say: TradeWords;
  kind: Kind | undefined;
  part: Part;
  note: Note | undefined;
}) {
  return (
    note?.problem && (
      <p class="problem" role="alert" id={`${id}-note`}>
        {problemText(say, kind, part, note.problem)}
      </p>
    )
  );
}

// A field told wrong is marked so, and tied to what was said of it.
const described = (id: string, note: Note | undefined) =>
  note?.problem
    ? { "aria-invalid": true as const, "aria-describedby": `${id}-note` }
    : {};

// A text field with its label and, for an account, the sheet's list as
// buttons under it.
function Entry({
  name,
  say,
  state,
  on,
  picks = [],
  group,
}: {
  name: Typed;
  say: TradeWords;
  state: FormState;
  on: Handlers;
  picks?: readonly string[];
  // What the list of buttons is called, for a screen reader.
  group?: string;
}) {
  const id = `trade-${name}`;
  const text = state.draft[name];
  return (
    <>
      <label for={id}>{labelOf(say, name, state.draft.kind)}</label>
      <input
        id={id}
        type="text"
        value={text}
        onInput={(event) => on.edit(name, event.currentTarget.value)}
      />
      {picks.length > 0 && (
        <fieldset class="picks" aria-label={group}>
          {picks.map((pick) => (
            <button
              key={pick}
              type="button"
              aria-pressed={text === pick}
              onClick={() => on.edit(name, pick)}
            >
              {pick}
            </button>
          ))}
        </fieldset>
      )}
    </>
  );
}

export function TradeFormView({
  language,
  lists,
  state,
  on,
}: {
  language: Language;
  lists: FormLists;
  state: FormState;
  on: Handlers;
}) {
  const say = words[language].trade;
  const { kind, date } = state.draft;
  return (
    <div class="trade">
      <label for="trade-kind">{labelOf(say, "kind")}</label>
      <select
        id="trade-kind"
        value={kind ?? ""}
        {...described("trade-kind", state.notes.kind)}
        onChange={(event) =>
          on.choose(
            lists.kinds.find((one) => one.kind === event.currentTarget.value)
              ?.kind,
          )
        }
        onBlur={() => on.leave("kind")}
      >
        <option value="">{say.chooseKind}</option>
        {lists.kinds.map((one) => (
          <option key={one.kind} value={one.kind}>
            {one.word}
          </option>
        ))}
      </select>
      <Under
        id="trade-kind"
        say={say}
        kind={kind}
        part="kind"
        note={state.notes.kind}
      />
      <label for="trade-date">{labelOf(say, "date")}</label>
      <input
        id="trade-date"
        type="date"
        value={textFromDay(date)}
        {...described("trade-date", state.notes.date)}
        onInput={(event) => on.date(dayFromText(event.currentTarget.value))}
        onBlur={() => on.leave("date")}
      />
      <Under
        id="trade-date"
        say={say}
        kind={kind}
        part="date"
        note={state.notes.date}
      />
      <Entry
        name="account"
        say={say}
        state={state}
        on={on}
        picks={lists.accounts}
        group={say.listed.account}
      />
      <Entry name="note" say={say} state={state} on={on} />
    </div>
  );
}
