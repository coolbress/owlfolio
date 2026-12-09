/// <reference types="node" />
import { execFileSync } from "node:child_process";
import {
  existsSync,
  mkdtempSync,
  readdirSync,
  readFileSync,
  rmSync,
} from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import { build } from "vite";
import { afterAll, beforeAll, expect, test } from "vitest";
import { configFor } from "../vite.config";

// Reads what a real build writes, under the served path and under another one:
// what Chrome installs is these files, not the configuration.
const folders: string[] = [];
const root = fileURLToPath(new URL("..", import.meta.url));

async function built(path: string) {
  const out = mkdtempSync(join(tmpdir(), "owlfolio-app-"));
  folders.push(out);
  await build({
    ...configFor(path),
    root,
    configFile: false,
    logLevel: "silent",
    build: { outDir: out, emptyOutDir: true },
  });
  const read = (file: string) => readFileSync(join(out, file), "utf8");
  const has = (url: string) =>
    url.startsWith(path) && existsSync(join(out, url.slice(path.length)));
  return { read, has, assets: readdirSync(join(out, "assets")) };
}

type Output = Awaited<ReturnType<typeof built>>;
let served: Output;
let again: Output;
let moved: Output;

beforeAll(async () => {
  served = await built("/owlfolio/");
  again = await built("/owlfolio/");
  moved = await built("/elsewhere/");
}, 60_000);

afterAll(() => {
  for (const folder of folders) rmSync(folder, { recursive: true });
});

const manifest = (output: Output) =>
  JSON.parse(output.read("manifest.webmanifest"));

test("the manifest installs the app as owlfolio, in its own window", () => {
  expect(manifest(served)).toMatchObject({
    name: "owlfolio",
    short_name: "owlfolio",
    display: "standalone",
    background_color: "#0B0B0C",
    theme_color: "#0B0B0C",
  });
  expect(served.read("index.html")).toContain(
    '<meta name="theme-color" content="#0B0B0C">',
  );
});

test("every icon the manifest and the page name is in the output", () => {
  const icons: { src: string; sizes: string; purpose: string }[] =
    manifest(served).icons;
  expect(icons.map(({ sizes, purpose }) => `${sizes} ${purpose}`)).toEqual([
    "192x192 any",
    "512x512 any",
    "512x512 maskable",
    "512x512 monochrome",
  ]);
  const linked = [
    ...served
      .read("index.html")
      .matchAll(/rel="(?:icon|apple-touch-icon)"[^>]*href="([^"]+)"/g),
  ].map((match) => match[1] ?? "");
  expect(linked).toHaveLength(4);
  for (const url of [...icons.map((icon) => icon.src), ...linked]) {
    expect(served.has(url), url).toBe(true);
  }
});

test("another served path moves the start, scope, id, icons and worker", () => {
  for (const [output, path] of [
    [served, "/owlfolio/"],
    [moved, "/elsewhere/"],
  ] as const) {
    const { start_url, scope, id, icons } = manifest(output);
    expect({ start_url, scope, id }).toEqual({
      start_url: path,
      scope: path,
      id: path,
    });
    for (const icon of icons) expect(output.has(icon.src), icon.src).toBe(true);
    // The app's own code registers the worker, from that path and for it.
    const code = output.assets
      .map((file) => output.read(`assets/${file}`))
      .join("\n");
    expect(code).toContain(`${path}sw.js`);
    expect(code).toMatch(new RegExp(`scope:\\s*["'\`]${path}["'\`]`));
    expect(output.read("index.html")).toContain(
      `href="${path}manifest.webmanifest"`,
    );
  }
});

const kept = (output: Output) =>
  [...output.read("sw.js").matchAll(/\{url:"([^"]+)",revision:([^}]+)\}/g)].map(
    (match) => ({ url: match[1] ?? "", revision: match[2] ?? "" }),
  );

test("the worker keeps the app's own build files only, under the commit", () => {
  const list = kept(served);
  const head = execFileSync("git", ["rev-parse", "HEAD"], {
    cwd: root,
    encoding: "utf8",
  }).trim();
  expect(list.map((entry) => entry.url)).toContain("index.html");
  expect(new Set(list.map((entry) => entry.url)).size).toBe(list.length);
  for (const { url, revision } of list) {
    expect(url).toMatch(
      /^(index\.html|manifest\.webmanifest|assets\/.+\.(js|css)|icons\/.+\.(png|svg))$/,
    );
    expect(revision, url).toBe(`"${head}"`);
  }
  expect(kept(again)).toEqual(list);
});

test("the worker stores nothing it fetches, and leaves a workbook alone", () => {
  const worker = served.read("sw.js");
  // No caching strategy at all: nothing from Google's hosts, or any other, is
  // stored as it is fetched.
  expect(worker).not.toMatch(
    /CacheFirst|CacheOnly|NetworkFirst|NetworkOnly|StaleWhileRevalidate/,
  );
  expect(worker).not.toMatch(/googleapis|accounts\.google/);
  // An address ending .xlsx is not answered with the app's page.
  expect(worker).toContain("denylist:[/\\.xlsx($|\\?)/]");
});

// Preact's XML namespace names are not addresses anything is fetched from.
const hosts = (file: string) =>
  [
    ...served
      .read(file)
      .replaceAll("http://www.w3.org/", "")
      .matchAll(/(?:https?:)?\/\/[a-z0-9-]+(?:\.[a-z0-9-]+)+/gi),
  ].map((match) => match[0]);

test("the page, its styles and the worker name no host; the code, ours and Google's", () => {
  const assets = served.assets.map((file) => `assets/${file}`);
  const code = assets.filter((file) => file.endsWith(".js"));
  const others = assets.filter((file) => !file.endsWith(".js"));
  for (const file of [
    "index.html",
    "manifest.webmanifest",
    "sw.js",
    ...others,
  ]) {
    expect(hosts(file), file).toEqual([]);
  }
  // The app's own address, Google's sign-in page and Google's APIs, the
  // Sheets API's own host among them (#164), and where Home's link opens the
  // spreadsheet (#172): a link a person taps, never a request the app makes.
  expect(new Set(code.flatMap(hosts))).toEqual(
    new Set([
      "https://coolbress.github.io",
      "https://accounts.google.com",
      "https://docs.google.com",
      "https://www.googleapis.com",
      "https://sheets.googleapis.com",
    ]),
  );
});
