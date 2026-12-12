/// <reference types="node" />
// What makes the built page installable (#160): the manifest, the brand's icons
// and the service worker. Every address here comes from the served path.
import { execFileSync } from "node:child_process";
import { readFileSync } from "node:fs";
import type { Plugin } from "vite";
import { VitePWA } from "vite-plugin-pwa";

const NIGHT = "#0B0B0C"; // brand/BRAND.md

const MANIFEST_ICONS = [
  { file: "icon-192.png", sizes: "192x192", purpose: "any" },
  { file: "icon-512.png", sizes: "512x512", purpose: "any" },
  { file: "icon-maskable-512.png", sizes: "512x512", purpose: "maskable" },
  { file: "icon-monochrome-512.png", sizes: "512x512", purpose: "monochrome" },
];

const PAGE_ICONS = [
  { file: "favicon.svg", rel: "icon", type: "image/svg+xml" },
  { file: "favicon-48.png", rel: "icon", sizes: "48x48" },
  { file: "favicon-32.png", rel: "icon", sizes: "32x32" },
  { file: "apple-touch-icon.png", rel: "apple-touch-icon" },
];

// The icons are taken from brand/assets at build time, so there is no second
// copy here to fall behind when brand/make_brand.py redraws one.
function brandIcons(path: string): Plugin {
  return {
    name: "owlfolio-brand-icons",
    apply: "build",
    buildStart() {
      for (const { file } of [...MANIFEST_ICONS, ...PAGE_ICONS]) {
        this.emitFile({
          type: "asset",
          fileName: `icons/${file}`,
          source: readFileSync(
            new URL(`../brand/assets/${file}`, import.meta.url),
          ),
        });
      }
    },
    // "head" appends: the charset tag stays first.
    transformIndexHtml: () => [
      {
        tag: "meta",
        attrs: { name: "theme-color", content: NIGHT },
        injectTo: "head" as const,
      },
      ...PAGE_ICONS.map(({ file, ...attrs }) => ({
        tag: "link",
        attrs: { ...attrs, href: `${path}icons/${file}` },
        injectTo: "head" as const,
      })),
    ],
  };
}

// The commit being built. A build outside a git checkout stops here.
export function buildCommit(): string {
  return execFileSync("git", ["rev-parse", "HEAD"], {
    cwd: new URL(".", import.meta.url),
    encoding: "utf8",
  }).trim();
}

export function pwa(path: string) {
  // The kept files are revised by the commit, not by their bytes (#3).
  const commit = buildCommit();
  return [
    brandIcons(path),
    VitePWA({
      // A new version waits until the person takes it, or the app is next
      // opened: a reload would lose what is being typed.
      registerType: "prompt",
      injectRegister: false, // src/main.tsx registers it
      includeManifestIcons: false, // globPatterns already lists them
      manifest: {
        name: "owlfolio",
        short_name: "owlfolio",
        id: path,
        start_url: path,
        scope: path,
        display: "standalone",
        background_color: NIGHT,
        theme_color: NIGHT,
        icons: MANIFEST_ICONS.map(({ file, ...icon }) => ({
          ...icon,
          src: `${path}icons/${file}`,
          type: "image/png",
        })),
      },
      // The plugin lists the manifest itself, past manifestTransforms.
      integration: {
        beforeBuildServiceWorker({ workbox }) {
          for (const entry of workbox.additionalManifestEntries ?? []) {
            if (typeof entry !== "string") entry.revision = commit;
          }
        },
      },
      workbox: {
        mode: "production", // the same worker when a test builds it
        // The app's build files only: the templates and their index are
        // written after the build, and no pattern matches them. There is no
        // runtimeCaching, so nothing fetched later is stored.
        globPatterns: ["**/*.{html,js,css,png,svg}"],
        globIgnores: ["sw.js", "workbox-*.js", "templates/**"],
        navigateFallbackDenylist: [/\.xlsx($|\?)/],
        manifestTransforms: [
          (entries) => ({
            manifest: entries.map((entry) => ({ ...entry, revision: commit })),
          }),
        ],
      },
    }),
  ];
}
