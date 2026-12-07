import { registerSW } from "virtual:pwa-register";
import { render } from "preact";
import { App } from "./App";
import { showLanguage } from "./language";
import { watchForUpdate } from "./update";

const root = document.getElementById("app");
if (root === null) throw new Error("index.html has no #app element");
const language = showLanguage();
render(<App language={language} />, root);

watchForUpdate(
  registerSW,
  async () => (await navigator.serviceWorker.getRegistration())?.waiting,
  (accept) =>
    render(<App language={language} update={() => void accept()} />, root),
  () => location.reload(),
);
