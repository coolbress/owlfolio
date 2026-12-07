import { type Language, words } from "./words";

export function App({ language }: { language: Language }) {
  return <h1>{words[language].name}</h1>;
}
