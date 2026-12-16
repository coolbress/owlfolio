// The app's own words, one table per language, looked up by key. A screen takes
// every word it shows from here. Words the sheet wrote (warnings, check
// messages) are not here: they are shown as written. The types' names are
// `kindWord`'s (trade.ts).
import { tradeWords } from "./tradeWords";

const en = {
  name: "owlfolio",
  updateReady: "A new version is ready.",
  update: "Update",
  // A screen's heading, and its name on the bar or the add button, is the word
  // of its own name (frame.ts).
  currency: "Base currency",
  find: "Your sheet",
  home: "Home",
  add: "Add trade",
  trades: "Trades",
  edit: "Edit trade",
  settings: "Settings",
  holdings: "Holdings",
  gains: "Gains and dividends",
  watch: "Watch and map",
  back: "Back",
  version: "Different sheet version",
  languageName: "English",
  signIn: "Sign in with Google",
  signOut: "Sign out",
  // Why a sign-in gave nothing: the words of `Failure` (signin.ts).
  cancelled: "Sign-in was cancelled.",
  failed: "Sign-in failed. Please try again.",
  again: "Please sign in again.",
  // The base-currency screen (#165).
  binned:
    "Your sheet is in Google Drive's bin. To get it back, restore it in Drive.",
  ask: "Which currency should totals be in?",
  forever: "It can't be changed later.",
  noEuroYen:
    "The euro and the yen aren't offered yet. A sheet started in dollars stays in dollars.",
  sheetLanguage: "Sheet language: English",
  timeZone: "Time zone",
  createSheet: "Create sheet",
  noList: "Couldn't load the currencies.",
  retry: "Try again",
  // Finding the sheet on an opening (#184). Never the newest by itself.
  finding: "Looking for your sheet…",
  pickAsk:
    "Your Drive has more than one sheet made by this app. Which one should open?",
  changedAt: (time: string) => `Changed ${time}`,
  findOffline:
    "The connection dropped, so your sheet couldn't be looked for. Check it and try again.",
  // Making the sheet (#166), under the button. Decided 2026-12-08.
  making: {
    find: "Looking for a sheet already made…",
    download: "Downloading the template…",
    upload: "Creating the sheet in Drive…",
    check: "Checking the sheet…",
    zone: "Setting the sheet's time zone…",
  },
  unmade: {
    find: "Couldn't search your Drive.",
    download: "Couldn't download the template.",
    upload: "Couldn't create the sheet in Drive.",
    check: "Couldn't check the new sheet.",
    zone: "Couldn't set the sheet's time zone. Try again to open the sheet; you'll be asked about it there.",
  },
  // The time zone (#167). Decided 2026-12-10: one paragraph, and what moves.
  zoneNotSet: (sheet: string) =>
    `The sheet's time zone couldn't be set; it reads ${sheet}. Try again to open the sheet; you'll be asked about it there.`,
  zoneAsk: (sheet: string, device: string) =>
    `The sheet's time zone is ${sheet}; this phone's is ${device}. Change the sheet's to ${device}? Past dates stay; only the sheet's "today" changes.`,
  zoneFailed: "Couldn't change the sheet's time zone.",
  zoneStays: (sheet: string) =>
    `The sheet's time zone couldn't be changed; it reads ${sheet}.`,
  zoneChange: "Change",
  zoneKeep: "Keep",
  noConnection:
    "The connection dropped, so the sheet wasn't made. Check it and try again.",
  updateApp:
    "The sheet template and this app are of different versions. Please update the app.",
  several: (count: number) =>
    `Your Drive has ${count} sheets made by this app, so none was opened. No sheet was changed.`,
  otherBase: (sheet: string, chosen: string) =>
    `The owlfolio sheet in your Drive is in ${sheet}; you chose ${chosen}.`,
  otherLanguage: (sheet: string, chosen: string) =>
    `The owlfolio sheet in your Drive is in ${sheet}; this app is in ${chosen}.`,
  unchanged: "The sheet was not changed.",
  // A cell with no value, in the sentences above.
  empty: "(empty)",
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
  // The rates Google gave could not be kept in the sheet (#175): one quiet
  // line, nothing else on the screen changes.
  ratesFailed: "Couldn't save the rates to the sheet.",
  // Home (#172). Decided 2026-12-10: the labels and the two captions are the
  // sheet's dashboard words, letter for letter (labels.py, labels_en.py).
  homeNone: "No trades yet.",
  homeFirst: "Add the first trade",
  homeTotal: "Total assets",
  homeNetIn: "Money in",
  homeNetInCash: "Deposits - withdrawals",
  homeNetInStock: "Buys - sells - income",
  homeGain: "Gain",
  // Home's second figure (#502): the sheet's holdings column W, "Today".
  homeToday: "Today",
  // The place of Home's two pictures (#502), until #503 and #504 fill it.
  homeTrend: "Asset trend",
  homeMap: "Today's map",
  homeSoon: "The charts are not ready yet.",
  // The rows' tiny pictures in words (#503).
  pictureClasses: (list: string) => `Shares by class: ${list}`,
  pictureIncome: (list: string) => `Dividends and interest by month: ${list}`,
  // Today's map (#503).
  homeNoMap: "This sheet has no figures for the map.",
  mapCash: "Cash",
  mapShare: (share: string) => `${share} of total assets`,
  mapHeld: (share: string, move: string | undefined) =>
    `${share} of the holdings, today ${move ?? "no value"}`,
  // Home's section rows (#502).
  // The person's own return, never a difference; #506 brings "Against the
  // benchmark" back with the sheet's names for one (#495, #496).
  rowReturn: "My return",
  rowReturnNote: (name?: string) =>
    name ? `Last 5 years · ${name} comparison not ready` : "Last 5 years",
  rowHoldings: "Holdings",
  rowHeld: (n: number) => (n === 1 ? "1 holding" : `${n} holdings`),
  rowGains: "Gains and dividends",
  rowTwelve: "Dividends and interest, 12 months",
  rowWatch: "Watch",
  rowWarns: (n: number) => `${n} to watch`,
  homeDividends: "Dividends",
  homeDividendLine: (year: string, twelve: string) =>
    `Dividends and interest this year: ${year}; last 12 months: ${twelve}.`,
  noValue: "no value",
  // Home's read time and button (top row, #502) and foot (#172). Decided
  // 2026-12-10: one button to read again, and the
  // notice that the values are Google Sheets' own.
  homeReadAt: (time: string) => `Read at ${time}`,
  homeRefresh: "Refresh",
  homeReading: "Reading…",
  homeNotice:
    "Values are Google Sheets' own (GOOGLEFINANCE), delayed up to 20 minutes. For information, not advice.",
  homeOpenSheet: "Open the spreadsheet",
  // Settings (#181). The language is a viewing choice kept on this phone; the
  // sheet's own language and base currency are lines, with no control.
  settingsLanguage: "App language",
  settingsFollow: "Follow the device",
  settingsAccount: "Account",
  settingsSheetLanguage: "Sheet language",
  settingsBuild: "App build",
  settingsVersions: (app: number, sheet?: number) =>
    sheet === undefined
      ? `Contract version: app ${app}`
      : `Contract version: app ${app}, sheet ${sheet}`,
  // The saved-rates switch, kept in the sheet (#130, #182).
  settingsRates: "Saved rates",
  settingsRatesLine:
    "The app writes Google's last exchange rates into your sheet, so foreign holdings keep a value when Google gives none. It is on unless you turn it off.",
  settingsRatesOn: "On",
  settingsRatesOff: "Off",
  settingsRatesMissing:
    "This sheet has no cell for this setting, so the app saves rates.",
  settingsRatesFailed:
    "Couldn't change it. The switch shows what the sheet says now.",
  settingsRatesChanged:
    "The sheet's setting was changed meanwhile. The switch shows what it says now.",
  // Add a trade (#176): its own table.
  trade: tradeWords.en,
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
    find: "내 시트",
    home: "홈",
    add: "거래 추가",
    trades: "거래",
    edit: "거래 고치기",
    settings: "설정",
    holdings: "보유 종목",
    gains: "번 돈·배당",
    watch: "눈여겨볼 것·지도",
    back: "뒤로",
    version: "시트 버전이 다릅니다",
    languageName: "한국어",
    signIn: "Google로 로그인",
    signOut: "로그아웃",
    cancelled: "로그인을 취소했습니다.",
    failed: "로그인하지 못했습니다. 다시 시도해 주세요.",
    again: "다시 로그인해 주세요.",
    binned:
      "쓰던 시트가 구글 드라이브 휴지통에 있습니다. 되살리려면 드라이브에서 복원해 주세요.",
    ask: "합계를 어느 통화로 볼까요?",
    forever: "나중에 바꿀 수 없습니다.",
    noEuroYen:
      "유로와 엔은 아직 고를 수 없습니다. 달러로 시작한 시트는 계속 달러입니다.",
    sheetLanguage: "시트 언어: 한국어",
    timeZone: "시간대",
    createSheet: "시트 만들기",
    noList: "통화 목록을 불러오지 못했습니다.",
    retry: "다시 시도",
    finding: "내 시트를 찾는 중…",
    pickAsk:
      "Drive에 이 앱이 만든 시트가 여러 개 있습니다. 어느 시트를 열까요?",
    changedAt: (time: string) => `마지막 수정 ${time}`,
    findOffline:
      "연결이 끊겨 시트를 찾아보지 못했습니다. 연결을 확인하고 다시 시도해 주세요.",
    making: {
      find: "이미 만든 시트를 찾는 중…",
      download: "템플릿을 받는 중…",
      upload: "Drive에 시트를 만드는 중…",
      check: "시트를 확인하는 중…",
      zone: "시트의 시간대를 맞추는 중…",
    },
    unmade: {
      find: "Drive를 찾아보지 못했습니다.",
      download: "템플릿을 받지 못했습니다.",
      upload: "Drive에 시트를 만들지 못했습니다.",
      check: "만든 시트를 확인하지 못했습니다.",
      zone: "시트의 시간대를 맞추지 못했습니다. 다시 시도하면 시트를 열고, 거기서 시간대를 물어봅니다.",
    },
    zoneNotSet: (sheet: string) =>
      `시트의 시간대를 맞추지 못했습니다. 시트는 ${sheet}(으)로 읽힙니다. 다시 시도하면 시트를 열고, 거기서 시간대를 물어봅니다.`,
    zoneAsk: (sheet: string, device: string) =>
      `시트의 시간대는 ${sheet}이고, 이 휴대폰은 ${device}입니다. 시트의 시간대를 ${device}로 바꿀까요? 지난 날짜는 그대로이고, 시트의 '오늘'만 바뀝니다.`,
    zoneFailed: "시트의 시간대를 바꾸지 못했습니다.",
    zoneStays: (sheet: string) =>
      `시트의 시간대를 바꾸지 못했습니다. 시트는 ${sheet}(으)로 읽힙니다.`,
    zoneChange: "바꾸기",
    zoneKeep: "그대로 두기",
    noConnection:
      "연결이 끊겨 시트를 만들지 못했습니다. 연결을 확인하고 다시 시도해 주세요.",
    updateApp: "시트 템플릿과 이 앱의 버전이 다릅니다. 앱을 업데이트해 주세요.",
    several: (count: number) =>
      `Drive에 이 앱이 만든 시트가 ${count}개 있어 어느 것도 열지 않았습니다. 시트는 바꾸지 않았습니다.`,
    otherBase: (sheet: string, chosen: string) =>
      `Drive에 있는 owlfolio 시트는 기준 통화가 ${sheet}이고, 고른 것은 ${chosen}입니다.`,
    otherLanguage: (sheet: string, chosen: string) =>
      `Drive에 있는 owlfolio 시트는 언어가 ${sheet}이고, 지금 언어는 ${chosen}입니다.`,
    unchanged: "시트는 바꾸지 않았습니다.",
    empty: "빈 칸",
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
    ratesFailed: "환율을 시트에 저장하지 못했습니다.",
    homeNone: "아직 거래가 없습니다.",
    homeFirst: "첫 거래 추가",
    homeTotal: "총자산",
    homeNetIn: "넣은 돈",
    homeNetInCash: "입금 - 출금",
    homeNetInStock: "매수 - 매도 - 배당",
    homeGain: "번 돈",
    homeToday: "오늘 변동",
    homeTrend: "자산 추이",
    homeMap: "오늘의 지도",
    homeSoon: "그림은 준비 중입니다.",
    pictureClasses: (list: string) => `자산군별 몫: ${list}`,
    pictureIncome: (list: string) => `월별 배당·이자: ${list}`,
    homeNoMap: "이 시트에는 지도를 그릴 값이 없습니다.",
    mapCash: "현금",
    mapShare: (share: string) => `총자산의 ${share}`,
    mapHeld: (share: string, move: string | undefined) =>
      `보유 종목 중 ${share}, 오늘 ${move ?? "값 없음"}`,
    rowReturn: "내 수익률",
    rowReturnNote: (name?: string) =>
      name ? `최근 5년 · ${name} 비교는 준비 중` : "최근 5년",
    rowHoldings: "보유 종목",
    rowHeld: (n: number) => `${n}종목`,
    rowGains: "번 돈·배당",
    rowTwelve: "최근 12개월 배당·이자",
    rowWatch: "눈여겨볼 것",
    rowWarns: (n: number) => `주의 ${n}`,
    homeDividends: "배당",
    // 를 after a last digit read with a vowel (2, 4, 5, 9), 을 otherwise.
    homeDividendLine: (year: string, twelve: string) =>
      `올해 배당·이자로 ${year}, 최근 12개월 ${twelve}${/[2459]$/.test(twelve) ? "를" : "을"} 받았습니다.`,
    noValue: "값 없음",
    homeReadAt: (time: string) => `읽은 시각 ${time}`,
    homeRefresh: "새로 읽기",
    homeReading: "읽는 중…",
    homeNotice:
      "값은 Google 시트(GOOGLEFINANCE)가 계산한 것으로 최대 20분 늦을 수 있습니다. 정보 제공용이며 투자 조언이 아닙니다.",
    homeOpenSheet: "스프레드시트 열기",
    settingsLanguage: "앱 언어",
    settingsFollow: "기기 설정 따르기",
    settingsAccount: "계정",
    settingsSheetLanguage: "시트 언어",
    settingsBuild: "앱 빌드",
    settingsVersions: (app: number, sheet?: number) =>
      sheet === undefined
        ? `계약 버전: 앱 ${app}`
        : `계약 버전: 앱 ${app}, 시트 ${sheet}`,
    settingsRates: "저장한 환율",
    settingsRatesLine:
      "앱이 Google 의 마지막 환율을 시트에 적어 두어서, Google 이 값을 주지 않을 때도 외화 보유분의 값이 남습니다. 끄지 않으면 켜져 있습니다.",
    settingsRatesOn: "켜짐",
    settingsRatesOff: "꺼짐",
    settingsRatesMissing:
      "이 시트에는 이 설정을 담는 칸이 없어서, 앱은 환율을 저장합니다.",
    settingsRatesFailed:
      "바꾸지 못했습니다. 스위치는 지금 시트에 적힌 값을 보여 줍니다.",
    settingsRatesChanged:
      "그 사이 시트의 설정이 바뀌었습니다. 스위치는 지금 시트에 적힌 값을 보여 줍니다.",
    trade: tradeWords.ko,
  },
} satisfies Record<string, typeof en>;

export type Language = keyof typeof words;
