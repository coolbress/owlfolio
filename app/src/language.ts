import { type Language, words } from "./words";

const KEY = "owlfolio.language";

function isLanguage(value: string | null | undefined): value is Language {
  return value != null && Object.hasOwn(words, value);
}

// The stored choice when it is a language the app has; else the first of the
// device's preferred languages it has; else English.
export function pickLanguage(
  device: readonly string[],
  stored: string | null,
): Language {
  if (isLanguage(stored)) return stored;
  const primary = device.map((tag) => tag.split("-")[0]?.toLowerCase());
  return primary.find(isLanguage) ?? "en";
}

function put(language: Language): Language {
  document.documentElement.lang = language;
  document.title = words[language].name;
  return language;
}

// A browser set to block site data throws on any use of localStorage. The app
// then follows the device: a choice is shown when made, but not remembered, so
// the next showLanguage() is the device's again.
function storedChoice(): string | null {
  try {
    return localStorage.getItem(KEY);
  } catch {
    return null;
  }
}

// The language the person chose on this phone, if any: Settings shows it as
// pressed, and "follow the device" when there is none.
export function chosenLanguage(): Language | undefined {
  const stored = storedChoice();
  return isLanguage(stored) ? stored : undefined;
}

// Puts the language to show on the page and returns it, for the screens.
export function showLanguage(): Language {
  return put(pickLanguage(navigator.languages, storedChoice()));
}

// The person's choice, kept on this phone; null follows the device again. The
// caller draws its screen again in the language returned.
export function chooseLanguage(choice: Language | null): Language {
  try {
    if (choice === null) localStorage.removeItem(KEY);
    else localStorage.setItem(KEY, choice);
  } catch {
    // Not kept (see storedChoice); it is still shown now.
  }
  return put(choice ?? pickLanguage(navigator.languages, null));
}
