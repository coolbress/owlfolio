// The add-a-trade form's words (#176), one table per language, kept with
// `words.ts` as `words[language].trade`. Decided 2026-12-10: the field names
// are the sheet's column names; a template line (`FIELD_HELP`) is the help of
// a field, but a Buy's and a Sell's amount says it is the total before fees
// and tax, and a split's quantity leaves out the template's bracket on the
// sign (#176); an exchange of currencies names its two currencies by what they
// were. A required field left empty names itself, in the tone of the number
// message. Words the sheet wrote (the types) are shown as written.
import type { Field, Kind, Part, Problem } from "./trade";

// Per type, per field: a field the type says nothing of is left out.
type PerKind = Partial<Record<Kind, Partial<Record<Field, string>>>>;

const en = {
  label: {
    date: "Date",
    account: "Account",
    kind: "Type",
    code: "Code",
    currency: "Currency",
    quantity: "Quantity",
    amount: "Amount",
    fee: "Fees and tax",
    note: "Note",
  },
  // A field's name where the type says more than the column does.
  renamed: {
    fx_buy: { code: "Currency bought", currency: "Currency paid" },
    fx_sell: { code: "Currency sold", currency: "Currency received" },
  } satisfies PerKind,
  help: {
    deposit: { amount: "Money in" },
    withdrawal: { amount: "Money out" },
    buy: { quantity: "Shares", amount: "Total before fees and tax" },
    sell: { quantity: "Shares", amount: "Total before fees and tax" },
    dividend: { amount: "Before tax", fee: "Tax withheld" },
    interest: { amount: "Before tax", fee: "Tax withheld" },
    fx_buy: { quantity: "How much", amount: "Paid" },
    fx_sell: { quantity: "How much", amount: "Received" },
    // Decided 2026-12-10 (#176): without the template's "(below 0 for a
    // reverse split)": the buttons give the sign, and a phone's keypad may
    // have no minus.
    split: { quantity: "Shares added" },
  } satisfies PerKind,
  // The currency field of every type that shows one.
  blankIsBase: "Blank means the base currency.",
  chooseKind: "Choose a type",
  listed: {
    account: "Accounts in the sheet",
    currency: "Currencies in the sheet",
  },
  // A split's two ways, as buttons above its quantity (#176).
  way: { split: "Split", reverse: "Reverse split", group: "Split or reverse" },
  // Shown under a number field when the number read is not the text typed.
  readAs: (plain: string) => `Read as ${plain}`,
  notNumber: "Enter a number.",
  need: {
    date: "Enter a date.",
    kind: "Choose a type.",
    code: "Enter a code.",
    quantity: "Enter a quantity.",
    amount: "Enter an amount.",
  },
  needBy: {
    fx_buy: { code: "Enter the currency bought." },
    fx_sell: { code: "Enter the currency sold." },
  } satisfies PerKind,
  // The save button and what a save answered (#177). The sheet's own sentence
  // about a saved row is shown as the sheet wrote it, never from here.
  save: {
    save: "Save",
    retry: "Try again",
    saved: "Saved.",
    unchecked: "Couldn't read the sheet's check of it.",
    failed: "Couldn't save. What you typed is kept.",
    signedOut: "Sign in again to save. What you typed is kept.",
    // Decided 2026-12-11: the button after a save refused for sign-in, and
    // the line over the form put back after it (#177).
    signIn: "Sign in again",
    restored: "Signed in again. Press Save to save it.",
    notPlaced: "The sheet could not be extended, so the trade was not saved.",
    // A retry found the first write and could not change it (#177).
    kept: "The first values are saved; your changes were not written.",
    // Decided 2026-12-10: after the sheet's sentence about a saved trade
    // (#177), change that row to the form's values, or leave it.
    fix: "Save changes",
    keep: "Keep as is",
    // Decided 2026-12-10: "back" off a form with unsaved input asks (#177).
    leave: "This trade isn't saved. Leave and discard it?",
    discard: "Discard and leave",
    stay: "Keep editing",
    // Decided 2026-12-10: a saved trade the sheet no longer holds (#177).
    missing: "This trade you saved is no longer in the sheet. Add it again?",
    addAgain: "Add again",
    dontAdd: "Don't add",
    addedAgain: "Added again.",
    notAdded: "Couldn't add it again.",
  },
};

export const tradeWords = {
  en,
  ko: {
    label: {
      date: "날짜",
      account: "계좌",
      kind: "구분",
      code: "종목·외화",
      currency: "통화",
      quantity: "수량",
      amount: "금액",
      fee: "수수료·세금",
      note: "메모",
    },
    renamed: {
      fx_buy: { code: "산 외화", currency: "낸 통화" },
      fx_sell: { code: "판 외화", currency: "받은 통화" },
    } satisfies PerKind,
    help: {
      deposit: { amount: "들어온 돈" },
      withdrawal: { amount: "나간 돈" },
      buy: { quantity: "주식 수", amount: "수수료·세금 빼기 전 총액" },
      sell: { quantity: "주식 수", amount: "수수료·세금 빼기 전 총액" },
      dividend: { amount: "세전", fee: "원천징수된 세금" },
      interest: { amount: "세전", fee: "원천징수된 세금" },
      fx_buy: { quantity: "산 양", amount: "낸 돈" },
      fx_sell: { quantity: "판 양", amount: "받은 돈" },
      split: { quantity: "늘어난 주식 수" },
    } satisfies PerKind,
    blankIsBase: "비우면 기준 통화입니다.",
    chooseKind: "구분 고르기",
    listed: {
      account: "시트의 계좌",
      currency: "시트의 통화",
    },
    way: { split: "분할", reverse: "병합", group: "분할 또는 병합" },
    // 으로 after a number's last digit read with a final consonant (0, 3, 6).
    readAs: (plain: string) =>
      `${plain}${/[036]$/.test(plain) ? "으로" : "로"} 읽음`,
    notNumber: "숫자를 입력해 주세요.",
    need: {
      date: "날짜를 입력해 주세요.",
      kind: "구분을 골라 주세요.",
      code: "종목을 입력해 주세요.",
      quantity: "수량을 입력해 주세요.",
      amount: "금액을 입력해 주세요.",
    },
    needBy: {
      fx_buy: { code: "산 외화를 입력해 주세요." },
      fx_sell: { code: "판 외화를 입력해 주세요." },
    } satisfies PerKind,
    save: {
      save: "저장",
      retry: "다시 시도",
      saved: "저장했습니다.",
      unchecked: "시트의 확인을 읽지 못했습니다.",
      failed: "저장하지 못했습니다. 입력한 내용은 그대로 있습니다.",
      signedOut:
        "저장하려면 다시 로그인해 주세요. 입력한 내용은 그대로 있습니다.",
      signIn: "다시 로그인",
      restored: "다시 로그인했습니다. 저장을 눌러 주세요.",
      notPlaced: "시트를 늘리지 못해 거래를 저장하지 못했습니다.",
      kept: "처음 값이 저장돼 있고, 고친 내용은 적히지 않았습니다.",
      fix: "고쳐서 저장",
      keep: "그대로 두기",
      leave: "저장하지 않은 거래가 있습니다. 버리고 나갈까요?",
      discard: "버리고 나가기",
      stay: "계속 적기",
      missing: "저장했던 이 거래가 시트에 없습니다. 다시 추가할까요?",
      addAgain: "다시 추가",
      dontAdd: "추가 안 함",
      addedAgain: "다시 추가했습니다.",
      notAdded: "다시 추가하지 못했습니다.",
    },
  } satisfies typeof en,
};

// The tables as the functions below take them: the per-type tables are keyed by
// any type and field, where each language's own lists only the ones it says.
export type TradeWords = Omit<typeof en, "renamed" | "help" | "needBy"> &
  Record<"renamed" | "help" | "needBy", PerKind>;

// A field's name on the screen: the column's, or the type's own for a field it
// names otherwise.
export const labelOf = (
  say: TradeWords,
  name: keyof TradeWords["label"],
  kind?: Kind,
): string => (kind && say.renamed[kind]?.[name as Field]) || say.label[name];

// What a field says of itself under its name, if the type says anything.
export const helpOf = (
  say: TradeWords,
  kind: Kind,
  field: Field,
): string | undefined =>
  field === "currency" ? say.blankIsBase : say.help[kind]?.[field];

// What a field left wrong says, once the person has left it. A date with
// nothing readable in it is an empty one; a code, a currency and the fees are
// never wrong, and are never asked here.
export function problemText(
  say: TradeWords,
  kind: Kind | undefined,
  part: Part,
  problem: Problem,
): string {
  if (problem === "notNumber" && part !== "date") return say.notNumber;
  const own = kind && say.needBy[kind]?.[part as Field];
  const text = own || (say.need as Partial<Record<Part, string>>)[part];
  if (text === undefined) throw new Error(`${part} is never asked for`);
  return text;
}
