// The holdings list's words (#173). Decided 2026-12-10: the sheet's own words,
// as on the rest of Home; a typed price is "Manual price" (the sheet's name for
// that cell), followed by its day where the sheet has one. A cell with no value
// is a dash, never 0.
import type { Language } from "./words";

export const holdingWords = {
  en: {
    title: "Holdings",
    // Decided 2026-12-10: column U is a share of all holdings' value, cash
    // left out, so the words say of what (#173).
    weight: (percent: string) => `${percent} of holdings`,
    // The holdings table (#505): its orders, its column titles, and what the
    // weight is a share of.
    sortBy: "Order by",
    orders: { weight: "By weight", today: "By today", rate: "By gain" },
    columns: {
      name: "Holding",
      weight: "Weight",
      value: (sign: string) => `Value (${sign})`,
      today: "Today",
      rate: "Gain",
    },
    weightNote: "Weight: share of all holdings",
    bandNote: "Share of total assets",
    gain: "Gain",
    quantity: "Quantity",
    average: "Average cost",
    price: "Price",
    today: "Today",
    realised: "Realized gain",
    income: "Dividends and interest",
    noQuote: "No quote",
    manual: (day: string | undefined) =>
      day === undefined ? "Manual price" : `Manual price ${day}`,
    none: "–",
    // The typed price's field and what a save of it came to (#174). Decided
    // 2026-12-11, each.
    field: (currency: string | undefined) =>
      currency === undefined ? "Manual price" : `Manual price (${currency})`,
    save: "Save",
    saving: "Saving…",
    saved: "Saved.",
    cleared: "Manual price cleared.",
    notNumber: "Enter a number.",
    notAbove0: "Enter a number above 0.",
    changed: (price: string | undefined) =>
      `This code's settings changed on the sheet, so nothing was saved. Manual price now: ${price ?? "none"}`,
    formula: (cells: string) =>
      `The sheet has a formula in this cell (${cells}), so nothing was saved. Change it on the sheet.`,
    full: "The ticker settings have no empty row, so nothing was saved. Empty an unused row on the sheet.",
    busySaving: "Another save is still running. Press Save again in a moment.",
    // Decided 2026-12-11 (#375): the text typed is promised kept, and said
    // put back, as the add-a-trade form says.
    signedOut: "Sign in again to save. What you typed is kept.",
    restored: "Signed in again. Press Save to save it.",
    failed: "Couldn't save.",
    unsure: "Couldn't confirm it was saved. The sheet was read again.",
    badZone: (zone: string) =>
      `This device doesn't know the sheet's time zone (${zone}), so the date couldn't be set and nothing was saved. Fix the time zone in the sheet's settings.`,
  },
  ko: {
    title: "보유종목",
    weight: (percent: string) => `보유종목 중 ${percent}`,
    sortBy: "정렬 순서",
    orders: { weight: "비중순", today: "오늘 등락순", rate: "손익순" },
    columns: {
      name: "종목",
      weight: "비중",
      value: (sign: string) => `금액 (${sign})`,
      today: "오늘",
      rate: "손익",
    },
    weightNote: "비중: 보유 종목 중의 몫",
    bandNote: "총자산의 몫",
    gain: "손익",
    quantity: "수량",
    average: "평균단가",
    price: "현재가",
    today: "오늘 등락",
    realised: "실현손익",
    income: "배당·이자",
    noQuote: "시세 없음",
    manual: (day: string | undefined) =>
      day === undefined ? "수동 현재가" : `수동 현재가 ${day}`,
    none: "–",
    field: (currency: string | undefined) =>
      currency === undefined ? "수동 현재가" : `수동 현재가 (${currency})`,
    save: "저장",
    saving: "저장 중…",
    saved: "저장했습니다.",
    cleared: "수동 현재가를 지웠습니다.",
    notNumber: "숫자를 입력해 주세요.",
    notAbove0: "0보다 큰 숫자를 입력해 주세요.",
    changed: (price: string | undefined) =>
      `시트에서 이 종목의 설정이 바뀌어 저장하지 않았습니다. 지금 수동 현재가: ${price ?? "없음"}`,
    formula: (cells: string) =>
      `시트의 이 칸(${cells})에 수식이 있어 저장하지 않았습니다. 시트에서 고쳐 주세요.`,
    full: "종목 설정에 빈 줄이 없어 저장하지 않았습니다. 시트에서 안 쓰는 줄을 비워 주세요.",
    busySaving: "다른 저장이 아직 끝나지 않았습니다. 잠시 뒤 다시 눌러 주세요.",
    signedOut: "저장하려면 다시 로그인해 주세요. 입력한 값은 남겨 둡니다.",
    restored: "다시 로그인했습니다. 저장을 눌러 주세요.",
    failed: "저장하지 못했습니다.",
    unsure: "저장됐는지 확인하지 못했습니다. 시트를 다시 읽었습니다.",
    badZone: (zone: string) =>
      `시트의 시간대(${zone})를 이 기기가 알지 못해 날짜를 정하지 못했고, 저장하지 않았습니다. 시트의 설정에서 시간대를 고쳐 주세요.`,
  },
} satisfies Record<Language, unknown>;
