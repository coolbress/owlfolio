import { defineConfig } from "vite";
import address from "./address.json" with { type: "json" };
import { pwa } from "./pwa.ts";

// The app is served under the Pages project path, from address.json: the one
// place the served address is written (#159). A file server shows the built
// folder only under that path; `npx vite preview` does.
export const configFor = (path: string) => ({ base: path, plugins: pwa(path) });

export default defineConfig(configFor(address.path));
