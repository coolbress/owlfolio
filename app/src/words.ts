// The app's own words, one table per language, looked up by key. A screen takes
// every word it shows from here. Words the sheet wrote (warnings, check
// messages, type words) are not here: they are shown as written.

const en = {
  name: "owlfolio",
};

export const words = {
  en,
  ko: { name: "owlfolio" },
} satisfies Record<string, typeof en>;

export type Language = keyof typeof words;
