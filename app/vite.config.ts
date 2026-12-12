import { defineConfig } from "vite";
import address from "./address.json" with { type: "json" };
import { buildCommit, pwa } from "./pwa.ts";

// The app is served under the Pages project path, from address.json: the one
// place the served address is written (#159). A file server shows the built
// folder only under that path; `npx vite preview` does. Settings shows the
// commit built (#181), its first seven characters.
export const configFor = (path: string) => ({
  base: path,
  plugins: pwa(path),
  define: { __BUILD__: JSON.stringify(buildCommit().slice(0, 7)) },
});

export default defineConfig(configFor(address.path));
