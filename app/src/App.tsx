import { type Language, words } from "./words";

export function App({
  language,
  update,
}: {
  language: Language;
  // Given when a new version waits; calling it takes that version.
  update?: () => void;
}) {
  const word = words[language];
  return (
    <>
      <h1>{word.name}</h1>
      {update && (
        <p role="status">
          {word.updateReady}{" "}
          <button type="button" onClick={update}>
            {word.update}
          </button>
        </p>
      )}
    </>
  );
}
