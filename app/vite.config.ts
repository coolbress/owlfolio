import { defineConfig } from "vite";

// Relative paths, so a file server shows the built folder at any path. Opened
// as a file (file://), the browser refuses the module script.
export default defineConfig({
  base: "./",
});
