// The commit this build was made from, put in at build time by vite.config.ts
// (#181), so a person can tell the owner which version they have. Outside a
// build (the tests) it is "dev".
declare const __BUILD__: string | undefined;

export const BUILD: string =
  typeof __BUILD__ === "string" && __BUILD__ !== "" ? __BUILD__ : "dev";
