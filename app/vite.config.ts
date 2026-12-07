import { defineConfig } from "vite";
import address from "./address.json" with { type: "json" };

// The app is served under the Pages project path, from address.json: the one
// place the served address is written (#159). A file server shows the built
// folder only under that path; `npx vite preview` does.
export default defineConfig({
  base: address.path,
});
