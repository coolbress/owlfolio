import { registerSW } from "virtual:pwa-register";
import { render } from "preact";
import contract from "../contract.json" with { type: "json" };
import { App } from "./App";
import { type Facts, openFrame, type Screen } from "./frame";
import { showLanguage } from "./language";
import { watchForUpdate } from "./update";
import "./style.css";

const root = document.getElementById("app");
if (root === null) throw new Error("index.html has no #app element");
const language = showLanguage();

// Nobody can sign in yet (#162). Kept in memory only: a reload forgets them.
let facts: Facts = { signedIn: false };
let screen: Screen = "start";
let update: (() => void) | undefined;

function draw(into: HTMLElement) {
  render(
    <App
      language={language}
      screen={screen}
      go={(to) => frame.go(to)}
      preview={() => {
        facts = { signedIn: true, sheetVersion: contract.version };
        frame.refresh();
      }}
      {...(update && { update })}
    />,
    into,
  );
}

const frame = openFrame(
  window,
  () => facts,
  () => {}, // the sign-in's reader comes with #162
  (next) => {
    screen = next;
    draw(root);
  },
);

watchForUpdate(
  registerSW,
  async () => (await navigator.serviceWorker.getRegistration())?.waiting,
  (accept) => {
    update = () => void accept();
    draw(root);
  },
  () => location.reload(),
);
