// The add-a-trade form's state, and what leaving a field says (#176), with no
// screen: the screen draws a state and calls these. Decided 2026-12-06: a field
// is judged on leaving it, never while typing, and its message goes once it is
// fixed. Decided 2026-12-10: nothing works out the amount from quantity and
// price, so no edit here sets a field the person did not.
import { dateFromDay, dayFromDate } from "./format";
import {
  type Draft,
  emptyDraft,
  type Field,
  type Kind,
  mayBeNegative,
  NUMBERS,
  type Part,
  type Problem,
  problemWith,
  readAs,
  shownFields,
  takenAway,
  todayIn,
} from "./trade";
import { labelOf, type TradeWords, tradeWords } from "./tradeWords";

// What is said under a field once it was left: what is wrong with it, and for
// a number the plain form it was read as, when that is not the text typed.
export type Note = {
  problem?: Problem | undefined;
  readAs?: string | undefined;
};

export type FormState = {
  draft: Draft;
  // Only the parts left at least once.
  notes: Partial<Record<Part, Note>>;
  // The person set the date: it no longer follows the sheet's today.
  dateTouched: boolean;
};

// The fields typed or filled by a tap on a listed account or currency.
export type Typed = "account" | "note" | Field;

export const startForm = (date?: number): FormState => ({
  draft: emptyDraft(date),
  notes: {},
  dateTouched: false,
});

function judge(draft: Draft, part: Part): Note {
  const { kind } = draft;
  const field = NUMBERS.find((one) => one === part);
  const shown =
    kind !== undefined && field && shownFields(kind).includes(field);
  return {
    problem: problemWith(draft, part),
    readAs: shown
      ? readAs(
          draft[field],
          mayBeNegative(kind, field),
          takenAway(draft, field),
        )
      : undefined,
  };
}

// A new draft, and the notes already shown judged again: a message goes once
// its field is fixed (or no longer shown), and is never raised by an edit or a
// change of type, which only `leave` does. The edited part keeps no "read as",
// which told of the text before.
function change(
  state: FormState,
  patch: Partial<Draft>,
  edited: string,
): FormState {
  const draft = { ...state.draft, ...patch };
  const notes: FormState["notes"] = {};
  for (const part of Object.keys(state.notes) as Part[]) {
    const note = judge(draft, part);
    // A message is only kept or cleared: raising one is for `leave`.
    const problem = note.problem && state.notes[part]?.problem;
    notes[part] = part === edited ? { problem } : { ...note, problem };
  }
  return { ...state, draft, notes };
}

export const edit = (state: FormState, field: Typed, text: string) =>
  change(state, { [field]: text }, field);

const TYPED: readonly Field[] = [
  "code",
  "currency",
  "quantity",
  "amount",
  "fee",
];

// Whether two types show one form: the same fields, each under the same label
// in every language (Buy and Sell; Deposit and Withdrawal). Help lines may
// differ.
export function sameForm(a: Kind, b: Kind): boolean {
  const fields = shownFields(a);
  return (
    fields.join() === shownFields(b).join() &&
    (Object.values(tradeWords) as TradeWords[]).every((say) =>
      fields.every(
        (field) => labelOf(say, field, a) === labelOf(say, field, b),
      ),
    )
  );
}

// Decided 2026-12-10 (#176): unless both types show one form, changing the
// type empties every field of the type, with its notes; only the date, account
// and note stay. Nothing is kept hidden for a return. A reverse split goes
// back to Split when the type leaves Split. The row still leaves unshown
// fields empty (`tradeRow`).
export function choose(state: FormState, kind: Kind | undefined): FormState {
  const from = state.draft.kind;
  const keep = from !== undefined && kind !== undefined && sameForm(from, kind);
  const emptied = keep ? [] : TYPED;
  const patch: Partial<Draft> = { kind };
  for (const field of emptied) patch[field] = "";
  if (kind !== "split") patch.reverse = false;
  const next = change(state, patch, "kind");
  const notes = { ...next.notes };
  for (const field of emptied) delete notes[field];
  return { ...next, notes };
}

// A split's shares added, or taken away (a reverse split).
export const reverse = (state: FormState, on: boolean) =>
  change(state, { reverse: on }, "reverse");

// The person's date, from the date input.
export const setDate = (
  state: FormState,
  date: number | undefined,
): FormState => ({ ...change(state, { date }, "date"), dateTouched: true });

// The sheet's today, once its time zone is known (decided 2026-12-10): the date
// starts at the phone's today, and moves to the sheet's only while the person
// has not set one. `now` is the phone's clock.
export const followZone = (
  state: FormState,
  zone: string,
  now: Date,
): FormState =>
  state.dateTouched
    ? state
    : change(state, { date: todayIn(zone, now) }, "date");

// The field was left: say what is wrong, and how a number was read.
export const leave = (state: FormState, part: Part): FormState => ({
  ...state,
  notes: { ...state.notes, [part]: judge(state.draft, part) },
});

const two = (n: number) => String(n).padStart(2, "0");

// A date input's text, `2026-12-10`, and the day number of the sheet's count.
// The count starts at day 1, 1899-12-31: an earlier date is no day for the sheet
// (the same rule as `problemWith`'s), and its text reads as no date.
export function textFromDay(day: number | undefined): string {
  if (day === undefined || !Number.isInteger(day) || day <= 0) return "";
  const { year, month, day: of } = dateFromDay(day);
  return `${String(year).padStart(4, "0")}-${two(month)}-${two(of)}`;
}

// Nothing for text that is no calendar day (`2026-02-31`) or an empty input.
export function dayFromText(text: string): number | undefined {
  const [, year, month, day] = text.match(/^(\d{4})-(\d{2})-(\d{2})$/) ?? [];
  if (!year || !month || !day) return undefined;
  const found = dayFromDate({
    year: Number(year),
    month: Number(month),
    day: Number(day),
  });
  return textFromDay(found) === text ? found : undefined;
}
