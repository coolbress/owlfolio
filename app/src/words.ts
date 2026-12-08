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
  // The "other version" screen (#164). Decided 2026-12-08: both numbers, and
  // what to do.
  versions: (sheet: number, app: number) =>
    `This sheet is version ${sheet}; this app reads version ${app}.`,
  newer: "Update the app to open it.",
  older: "Make a new sheet to use this app. This sheet was not changed.",
  noVersion:
    "This sheet has no owlfolio version. Make a new sheet to use this app. This sheet was not changed.",
  // Why the last read of the sheet gave nothing new (reading.ts), under the
  // heading. Decided 2026-12-08.
  busy: "Google Sheets is busy. Please try again in a moment.",
  readFailed: "Couldn't read the sheet.",
  unreachable:
    "This sheet can't be opened. It was deleted, or this app's access was removed.",
  just: "Just refreshed.",
};

// 을 or 를 after a number read in Korean: 을 after a final consonant.
const object = (n: number) => (/[013678]$/.test(String(n)) ? "을" : "를");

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
    versions: (sheet: number, app: number) =>
      `이 시트는 버전 ${sheet}이고, 이 앱은 버전 ${app}${object(app)} 읽습니다.`,
    newer: "앱을 업데이트하면 열 수 있습니다.",
    older: "이 앱에서는 새 시트를 만들어 주세요. 이 시트는 바꾸지 않았습니다.",
    noVersion:
      "이 시트에는 owlfolio 버전이 없습니다. 이 앱에서는 새 시트를 만들어 주세요. 이 시트는 바꾸지 않았습니다.",
    busy: "지금 Google 시트가 바쁩니다. 잠시 뒤 다시 시도해 주세요.",
    readFailed: "시트를 읽지 못했습니다.",
    unreachable:
      "이 시트를 열 수 없습니다. 지워졌거나 이 앱의 접근 권한이 없어졌습니다.",
    just: "방금 새로 읽었습니다.",
  },
} satisfies Record<string, typeof en>;

export type Language = keyof typeof words;
