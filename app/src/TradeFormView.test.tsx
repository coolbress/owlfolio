import type { ComponentChildren, VNode } from "preact";
import { renderToString } from "preact-render-to-string";
import { expect, test } from "vitest";
import { dayFromDate } from "./format";
import { TradeFormView } from "./TradeFormView";
import { type Field, KINDS, offeredKinds, shownFields } from "./trade";
import {
  choose,
  edit,
  type FormState,
  leave,
  reverse,
  startForm,
} from "./tradeForm";
import type { FormLists } from "./tradeLists";
import type { Language } from "./words";

const day = dayFromDate({ year: 2026, month: 12, day: 10 });
const FIELDS: Field[] = ["code", "currency", "quantity", "amount", "fee"];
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

const ignored = {
  edit() {},
  leave() {},
  choose() {},
  date() {},
  reverse() {},
};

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
      on={ignored}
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

test("the types are named in the screen's language, whatever words the sheet holds", () => {
  const state = choose(startForm(day), "buy");
  const options = (html: string) =>
    [...html.matchAll(/<option[^>]*>([^<]*)</g)].map(([, name]) => name);
  for (const sheet of [KO, EN]) {
    const english = draw(state, "en", lists(sheet));
    expect(options(english)).toEqual(["Choose a type", ...EN]);
    expect(english).toContain('<option selected value="buy">Buy</option>');
    const korean = draw(state, "ko", lists(sheet));
    expect(options(korean)).toEqual(["구분 고르기", ...KO]);
    expect(korean).toContain('<option selected value="buy">매수</option>');
  }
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
    reverse: (...args: unknown[]) => calls.push(["reverse", ...args]),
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

test.each(KINDS)(
  "a %s shows its own fields, and the always-shown ones",
  (kind) => {
    const html = draw(choose(startForm(day), kind));
    for (const field of FIELDS) {
      expect(tag(html, field) !== undefined, `${kind} ${field}`).toBe(
        shownFields(kind).includes(field),
      );
    }
    for (const always of ["kind", "date", "account", "note"]) {
      expect(tag(html, always), always).toBeDefined();
    }
  },
);

test("each field has a label that names it, in both languages", () => {
  for (const [language, words] of [
    ["en", EN],
    ["ko", KO],
  ] as const) {
    const html = draw(choose(startForm(day), "buy"), language, lists(words));
    for (const id of FIELDS) {
      expect(html, `${language} ${id}`).toContain(`<label for="trade-${id}">`);
    }
  }
  const ko = draw(choose(startForm(day), "buy"), "ko", lists(KO));
  for (const label of ["종목·외화", "통화", "수량", "금액", "수수료·세금"]) {
    expect(ko).toContain(`>${label}</label>`);
  }
  expect(draw(choose(startForm(day), "buy"))).toContain(
    ">Fees and tax</label>",
  );
});

test("a buy's amount is the total before fees and tax; an exchange names its currencies", () => {
  expect(draw(choose(startForm(day), "buy"))).toContain(
    "Total before fees and tax",
  );
  expect(draw(choose(startForm(day), "sell"), "ko", lists(KO))).toContain(
    "수수료·세금 빼기 전 총액",
  );
  const exchange = draw(choose(startForm(day), "fx_buy"), "ko", lists(KO));
  expect(exchange).toContain(">산 외화</label>");
  expect(exchange).toContain(">낸 통화</label>");
  expect(draw(choose(startForm(day), "fx_sell"))).toContain(
    ">Currency received</label>",
  );
});

test("a split asks whether shares were added or taken away, as two buttons (#176)", () => {
  const split = choose(startForm(day), "split");
  const html = draw(split);
  expect(html).toContain('aria-pressed="true">Split</button>');
  expect(html).toContain('aria-pressed="false">Reverse split</button>');
  expect(draw(reverse(split, true))).toContain(
    'aria-pressed="true">Reverse split</button>',
  );
  expect(draw(split, "ko")).toContain(">병합</button>");
  // The buttons give the sign: the help no longer asks for a minus.
  expect(html).toContain(">Shares added</small>");
  expect(draw(split, "ko")).toContain(">늘어난 주식 수</small>");
  // The quantity keeps the number pad, as every other number field does.
  expect(tag(html, "quantity")).toMatch(/inputmode="decimal"/i);
  expect(draw(choose(startForm(day), "buy"))).not.toContain("Reverse split");
  const calls: boolean[] = [];
  const tree = elements(
    <TradeFormView
      language="en"
      lists={lists()}
      state={split}
      on={{ ...ignored, reverse: (on: boolean) => calls.push(on) }}
    />,
  );
  for (const name of ["Reverse split", "Split"]) {
    tree
      .find((one) => one.type === "button" && one.props.children === name)
      ?.props.onClick?.({ currentTarget: { value: "" } });
  }
  expect(calls).toEqual([true, false]);
});

test("quantity, amount and fees are text fields with a decimal keypad", () => {
  const html = draw(choose(startForm(day), "dividend"));
  for (const id of ["amount", "fee"]) {
    expect(tag(html, id)).toMatch(/type="text"/);
    expect(tag(html, id)).toMatch(/inputmode="decimal"/i);
  }
  expect(tag(html, "code")).not.toMatch(/inputmode/i);
  expect(tag(html, "account")).not.toMatch(/inputmode/i);
});

test("the currency is a text field with the sheet's currencies as buttons, and blank is the base", () => {
  const html = draw(choose(startForm(day), "deposit"));
  expect(tag(html, "currency")).toMatch(/type="text"/);
  expect(html).toMatch(/aria-label="Currencies in the sheet"/);
  expect(html).toMatch(/>USD<\/button>/);
  expect(html).toContain("Blank means the base currency.");
  expect(draw(choose(startForm(day), "buy"), "ko", lists(KO))).toContain(
    "비우면 기준 통화입니다.",
  );
  const plain = draw(
    choose(startForm(day), "deposit"),
    "en",
    lists(EN, { accounts: [], currencies: [] }),
  );
  expect(plain).not.toContain("<button");
  expect(tag(plain, "currency")).toBeDefined();
});

test("nothing is said before a field is left, then what is wrong, then it goes", () => {
  const typed = edit(choose(startForm(day), "deposit"), "amount", "abc");
  expect(draw(typed)).not.toContain('class="problem"');
  const left = leave(typed, "amount");
  expect(draw(left)).toContain("Enter a number.");
  expect(draw(left, "ko", lists(KO))).toContain("숫자를 입력해 주세요.");
  expect(tag(draw(left), "amount")).toContain('aria-invalid="true"');
  // Tied to its help and to what was said: both are read with the field.
  expect(tag(draw(left), "amount")).toContain(
    'aria-describedby="trade-amount-help trade-amount-note"',
  );
  const empty = leave(choose(startForm(day), "deposit"), "amount");
  expect(draw(empty)).toContain("Enter an amount.");
  expect(draw(empty, "ko", lists(KO))).toContain("금액을 입력해 주세요.");
  expect(draw(edit(empty, "amount", "5"))).not.toContain('class="problem"');
});

test("a number read as another is said on leaving, and one read as typed is not", () => {
  const read = (text: string, language: Language = "en") =>
    draw(
      leave(edit(choose(startForm(day), "buy"), "quantity", text), "quantity"),
      language,
      lists(language === "en" ? EN : KO),
    );
  // Said aloud when it appears, and tied to its field.
  expect(read("1,500")).toContain(
    '<p class="quiet" role="status" id="trade-quantity-read">Read as 1500</p>',
  );
  expect(tag(read("1,500"), "quantity")).toContain("trade-quantity-read");
  expect(read("1,500")).toContain("Read as 1500");
  expect(read("1.500")).toContain("Read as 1.5");
  expect(read("2,5")).toContain("Read as 2.5");
  expect(read("1.300.000,50")).toContain("Read as 1300000.5");
  expect(read("2.5")).not.toContain("Read as");
  expect(read("1500")).not.toContain("Read as");
  expect(read("1,500", "ko")).toContain("1500으로 읽음");
});

test("typing a quantity leaves the amount empty: nothing works it out", () => {
  const state = leave(
    edit(edit(choose(startForm(day), "buy"), "code", "AAPL"), "quantity", "10"),
    "quantity",
  );
  const html = draw(state);
  expect(tag(html, "quantity")).toContain('value="10"');
  expect(tag(html, "amount")).not.toMatch(/value="[^"]/);
  expect(html).not.toContain("Read as");
  // Typing in the quantity field reaches the state as the quantity alone.
  const calls: unknown[][] = [];
  const tree = elements(
    <TradeFormView
      language="en"
      lists={lists()}
      state={state}
      on={{
        edit: (...args) => calls.push(args),
        leave: (...args) => calls.push(["leave", ...args]),
        choose() {},
        date() {},
        reverse() {},
      }}
    />,
  );
  const quantity = tree.find((one) => one.props.id === "trade-quantity");
  quantity?.props.onInput?.({ currentTarget: { value: "12" } });
  quantity?.props.onBlur?.({ currentTarget: { value: "12" } });
  // A tap on a listed currency fills the currency field.
  const usd = tree.find(
    (one) => one.type === "button" && one.props.children === "USD",
  );
  expect(usd).toBeDefined();
  usd?.props.onClick?.({ currentTarget: { value: "" } });
  expect(calls).toEqual([
    ["quantity", "12"],
    ["leave", "quantity"],
    ["currency", "USD"],
  ]);
});
