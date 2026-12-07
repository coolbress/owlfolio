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
  languageName: "English",
  signIn: "Sign in with Google",
  signOut: "Sign out",
  // Why a sign-in gave nothing: the words of `Failure` (signin.ts).
  cancelled: "Sign-in was cancelled.",
  failed: "Sign-in failed. Please try again.",
  again: "Please sign in again.",
  // The base-currency screen (#165).
  ask: "Which currency should totals be in?",
  forever: "It can't be changed later.",
  noEuroYen:
    "The euro and the yen aren't offered yet. A sheet started in dollars stays in dollars.",
  sheetLanguage: "Sheet language: English",
  timeZone: "Time zone",
  createSheet: "Create sheet",
  notReady: "Creating the sheet isn't ready yet.",
  noList: "Couldn't load the currencies.",
  retry: "Try again",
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
    languageName: "한국어",
    signIn: "Google로 로그인",
    signOut: "로그아웃",
    cancelled: "로그인을 취소했습니다.",
    failed: "로그인하지 못했습니다. 다시 시도해 주세요.",
    again: "다시 로그인해 주세요.",
    ask: "합계를 어느 통화로 볼까요?",
    forever: "나중에 바꿀 수 없습니다.",
    noEuroYen:
      "유로와 엔은 아직 고를 수 없습니다. 달러로 시작한 시트는 계속 달러입니다.",
    sheetLanguage: "시트 언어: 한국어",
    timeZone: "시간대",
    createSheet: "시트 만들기",
    notReady: "시트 만들기는 아직 준비 중입니다.",
    noList: "통화 목록을 불러오지 못했습니다.",
    retry: "다시 시도",
  },
} satisfies Record<string, typeof en>;

export type Language = keyof typeof words;
