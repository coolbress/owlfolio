import type { ComponentChildren, VNode } from "preact";
import { renderToString } from "preact-render-to-string";
import { expect, test } from "vitest";
import { dayFromDate } from "./format";
import { TradeFormView } from "./TradeFormView";
import { offeredKinds } from "./trade";
import { choose, edit, type FormState, leave, startForm } from "./tradeForm";
import type { FormLists } from "./tradeLists";
import type { Language } from "./words";

const day = dayFromDate({ year: 2026, month: 12, day: 10 });
const KO = "입금|출금|매수|매도|배당|이자|외화 사기|외화 팔기|분할".split("|");
const EN =
  "Deposit|Withdrawal|Buy|Sell|Dividend|Interest|Buy currency|Sell currency|Split".split(
    "|",
  );

const lists = (words = EN, extra: Partial<FormLists> = {}): FormLists => ({
  kinds: offeredKinds(words),
  accounts: ["Brokerage", "Pension"],
  currencies: ["KRW", "USD"],
  ...extra,
});

const draw = (
  state: FormState,
  language: Language = "en",
  shown: FormLists = lists(),
) =>
  renderToString(
    <TradeFormView
      language={language}
      lists={shown}
      state={state}
      on={{ edit() {}, leave() {}, choose() {}, date() {} }}
    />,
  );

// The opening tag of the field with this id.
const tag = (html: string, id: string) =>
  new RegExp(`<(?:input|select)[^>]*id="trade-${id}"[^>]*>`).exec(html)?.[0];

test("the type comes first, then the date, the account and the note", () => {
  const html = draw(startForm(day));
  const places = ["kind", "date", "account", "note"].map((id) =>
    html.indexOf(`id="trade-${id}"`),
  );
  expect(places.every((at) => at > 0)).toBe(true);
  expect(places).toEqual([...places].sort((a, b) => a - b));
});

test("each of them has a label that names it, in both languages", () => {
  for (const [language, words] of [
    ["en", EN],
    ["ko", KO],
  ] as const) {
    const html = draw(startForm(day), language, lists(words));
    for (const id of ["kind", "date", "account", "note"]) {
      expect(html, `${language} ${id}`).toContain(`<label for="trade-${id}">`);
    }
  }
  const ko = draw(startForm(day), "ko", lists(KO));
  for (const label of ["구분", "날짜", "계좌", "메모"]) {
    expect(ko).toContain(`>${label}</label>`);
  }
  expect(draw(startForm(day))).toContain(">Account</label>");
});

test("the sheet's own type words are shown, whatever language the screen is in", () => {
  const state = choose(startForm(day), "buy");
  const korean = draw(state, "en", lists(KO));
  expect(korean).toContain(">Type</label>");
  expect(korean).toContain('<option selected value="buy">매수</option>');
  const english = draw(state, "ko", lists(EN));
  expect(english).toContain(">구분</label>");
  expect(english).toContain('<option selected value="buy">Buy</option>');
});

test("a type the sheet lists is chosen from the list, and none is chosen first", () => {
  const html = draw(startForm(day), "en", lists(["Deposit", "Fee", "Buy"]));
  // Nothing chosen: the first option, with no value, is the one selected.
  expect(html).toContain("<option selected value>Choose a type</option>");
  expect(html).toContain(">Deposit</option>");
  expect(html).not.toContain(">Fee</option>");
});

test("the date is a date input that leans on no minimum, maximum or clearing", () => {
  const date = tag(draw(startForm(day)), "date") ?? "";
  expect(date).toContain('type="date"');
  expect(date).toContain('value="2026-12-10"');
  expect(date).not.toMatch(/min=|max=|required/);
});

test("the account is a text field with the sheet's accounts as buttons", () => {
  const state = edit(startForm(day), "account", "Pension");
  const html = draw(state);
  expect(tag(html, "account")).toMatch(/type="text"/);
  expect(html).toMatch(/aria-pressed="true"[^>]*>Pension</);
  expect(html).toMatch(/aria-pressed="false"[^>]*>Brokerage</);
  // A value that is not in the list is kept in the field.
  const own = draw(edit(state, "account", "Savings"));
  expect(tag(own, "account")).toContain('value="Savings"');
  expect(own).not.toMatch(/aria-pressed="true"/);
});

test("with no list the account is a plain text field", () => {
  const html = draw(startForm(day), "en", lists(EN, { accounts: [] }));
  expect(html).not.toContain("<button");
  expect(tag(html, "account")).toBeDefined();
});

test("a date or a type left empty is told on leaving, and not before", () => {
  expect(draw(startForm())).not.toContain('class="problem"');
  expect(draw(leave(startForm(), "date"))).toContain("Enter a date.");
  const kind = draw(leave(startForm(day), "kind"), "ko", lists(KO));
  expect(kind).toContain("구분을 골라 주세요.");
  expect(draw(choose(leave(startForm(day), "kind"), "buy"))).not.toContain(
    'class="problem"',
  );
});

test("a message is tied to its field, which is marked wrong", () => {
  const html = draw(leave(leave(startForm(), "date"), "kind"));
  for (const id of ["date", "kind"]) {
    expect(tag(html, id), id).toContain('aria-invalid="true"');
    expect(tag(html, id), id).toContain(`aria-describedby="trade-${id}-note"`);
    expect(html).toContain(`role="alert" id="trade-${id}-note"`);
  }
  expect(tag(draw(startForm(day)), "date")).not.toContain("aria-invalid");
});

// Every element of the form's tree, the components drawn out, to reach the
// handlers a person's touch would call.
type Touch = { currentTarget: { value: string } };
type Props = { id?: string; children?: ComponentChildren } & Partial<
  Record<"onChange" | "onInput" | "onBlur" | "onClick", (event: Touch) => void>
>;

function elements(node: ComponentChildren, into: VNode<Props>[] = []) {
  if (Array.isArray(node)) {
    for (const one of node) elements(one, into);
  } else if (node && typeof node === "object") {
    const one = node as VNode<Props>;
    into.push(one);
    elements(
      typeof one.type === "function"
        ? (one.type as (props: unknown) => ComponentChildren)(one.props)
        : one.props.children,
      into,
    );
  }
  return into;
}

test("what a person does reaches the state: type, date, leaving, a tap on a listed account", () => {
  const calls: unknown[][] = [];
  const on = {
    edit: (...args: unknown[]) => calls.push(["edit", ...args]),
    leave: (...args: unknown[]) => calls.push(["leave", ...args]),
    choose: (...args: unknown[]) => calls.push(["choose", ...args]),
    date: (...args: unknown[]) => calls.push(["date", ...args]),
  };
  const tree = elements(
    <TradeFormView
      language="en"
      lists={lists()}
      state={startForm(day)}
      on={on}
    />,
  );
  // What the field with this id does when it gets this event.
  const touch = (
    id: string,
    event: "onChange" | "onInput" | "onBlur",
    value = "",
  ) => {
    const found = tree.find((one) => one.props.id === `trade-${id}`);
    expect(found, id).toBeDefined();
    found?.props[event]?.({ currentTarget: { value } });
  };
  touch("kind", "onChange", "buy");
  touch("kind", "onChange", "");
  touch("kind", "onBlur");
  touch("date", "onInput", "2026-12-11");
  touch("date", "onInput", "");
  touch("date", "onBlur");
  touch("account", "onInput", "Savings");
  const pension = tree.find(
    (one) => one.type === "button" && one.props.children === "Pension",
  );
  expect(pension).toBeDefined();
  pension?.props.onClick?.({ currentTarget: { value: "" } });
  expect(calls).toEqual([
    ["choose", "buy"],
    ["choose", undefined],
    ["leave", "kind"],
    ["date", day + 1],
    ["date", undefined],
    ["leave", "date"],
    ["edit", "account", "Savings"],
    ["edit", "account", "Pension"],
  ]);
});
