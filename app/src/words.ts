// The app's own words, one table per language, looked up by key. A screen takes
// every word it shows from here. Words the sheet wrote (warnings, check
// messages, type words) are not here: they are shown as written.

const en = {
  name: "owlfolio",
  updateReady: "A new version is ready.",
  update: "Update",
  // A screen's heading, and its name on the bar or the add button, is the word
  // of its own name (frame.ts).
  currency: "Base currency",
  home: "Home",
  add: "Add trade",
  trades: "Trades",
  settings: "Settings",
  version: "Different sheet version",
  preview: "Preview screens",
};

export const words = {
  en,
  ko: {
    name: "owlfolio",
    updateReady: "새 버전이 준비됐습니다.",
    update: "업데이트",
    currency: "기준 통화",
    home: "홈",
    add: "거래 추가",
    trades: "거래",
    settings: "설정",
    version: "시트 버전이 다릅니다",
    preview: "화면 미리보기",
  },
} satisfies Record<string, typeof en>;

export type Language = keyof typeof words;
