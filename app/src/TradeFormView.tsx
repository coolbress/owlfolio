// The add-a-trade form, drawn from its state (#176). Decided 2026-12-10: the
// type first, then the date, the account, the type's own fields and the note;
// labels are the sheet's column names; the type is a native select and the date
// a native date input; an account and a currency are text fields with the
// sheet's list under them as buttons that fill the field. The form has no
// button: saving is another ticket's (#177). Decided 2026-12-13 (#179): a type
// is named in the screen's language; the row still takes the sheet's word.
import { type Kind, kindWord, NUMBERS, type Part, shownFields } from "./trade";
import {
  dayFromText,
  type FormState,
  type Note,
  type Typed,
  textFromDay,
} from "./tradeForm";
import type { FormLists } from "./tradeLists";
import { helpOf, labelOf, problemText, type TradeWords } from "./tradeWords";
import { type Language, words } from "./words";

// What the screen does with what the person does.
export type Handlers = {
  edit: (field: Typed, text: string) => void;
  leave: (part: Part) => void;
  choose: (kind: Kind | undefined) => void;
  date: (day: number | undefined) => void;
  reverse: (on: boolean) => void;
};

// A split's shares added or taken away, above its quantity: the number pad has
// no minus on every phone (#176).
function Way({
  say,
  on,
  state,
}: {
  say: TradeWords;
  on: Handlers;
  state: FormState;
}) {
  const away = state.draft.reverse === true;
  return (
    <fieldset class="picks" aria-label={say.way.group}>
      {([false, true] as const).map((choice) => (
        <button
          key={String(choice)}
          type="button"
          aria-pressed={choice === away}
          onClick={() => on.reverse(choice)}
        >
          {choice ? say.way.reverse : say.way.split}
        </button>
      ))}
    </fieldset>
  );
}

// Under a field once it was left: what is wrong with it, or how a number was
// read when that is not the text typed.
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
    <>
      {note?.problem && (
        <p class="problem" role="alert" id={`${id}-note`}>
          {problemText(say, kind, part, note.problem)}
        </p>
      )}
      {note?.readAs && (
        <p class="quiet" role="status" id={`${id}-read`}>
          {say.readAs(note.readAs)}
        </p>
      )}
    </>
  );
}

// A field told wrong is marked so, and tied to what was said of it.
const described = (id: string, note: Note | undefined) =>
  note?.problem
    ? { "aria-invalid": true as const, "aria-describedby": `${id}-note` }
    : {};

// A text field with its label, its help, what was said of it on leaving, and,
// for an account or a currency, the sheet's list as buttons under it.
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
  const { kind } = state.draft;
  const text = state.draft[name];
  // The account and the note are judged by nothing: they have no part.
  const part = name === "account" || name === "note" ? undefined : name;
  const note = part && state.notes[part];
  const help = kind && part ? helpOf(say, kind, part) : undefined;
  const says = [
    help && `${id}-help`,
    note?.problem && `${id}-note`,
    note?.readAs && `${id}-read`,
  ].filter(Boolean);
  return (
    <>
      <label for={id}>{labelOf(say, name, kind)}</label>
      <input
        id={id}
        type="text"
        value={text}
        {...(part &&
          NUMBERS.includes(part) && { inputMode: "decimal" as const })}
        aria-invalid={note?.problem ? true : undefined}
        aria-describedby={says.join(" ") || undefined}
        onInput={(event) => on.edit(name, event.currentTarget.value)}
        onBlur={() => part && on.leave(part)}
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
      {help && (
        <small class="quiet" id={`${id}-help`}>
          {help}
        </small>
      )}
      {part && <Under id={id} say={say} kind={kind} part={part} note={note} />}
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
            {kindWord(one.kind, language)}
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
      {kind === "split" && <Way say={say} on={on} state={state} />}
      {(kind ? shownFields(kind) : []).map((field) => (
        <Entry
          key={field}
          name={field}
          say={say}
          state={state}
          on={on}
          {...(field === "currency" && {
            picks: lists.currencies,
            group: say.listed.currency,
          })}
        />
      ))}
      <Entry name="note" say={say} state={state} on={on} />
    </div>
  );
}
