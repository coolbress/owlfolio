import { registerSW } from "virtual:pwa-register";
import { render } from "preact";
import { App } from "./App";
import { openSession, type View } from "./session";
import { watchForUpdate } from "./update";
import "./style.css";

const root = document.getElementById("app");
if (root === null) throw new Error("index.html has no #app element");

let view: View | undefined;
let update: (() => void) | undefined;

function draw(into: HTMLElement) {
  if (view) render(<App {...view} {...(update && { update })} />, into);
}

openSession(
  window,
  (next) => {
    view = next;
    draw(root);
  },
  (url, by) => location[by](url),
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
