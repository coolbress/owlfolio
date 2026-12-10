// The app's table of the nine types' words and fields is a copy of the
// template's (#176). These tests read the template's own Python files, so a
// change to a word or to a type's cells there fails here until the app's table
// follows. The way `Home.test.tsx` reads the dashboard's words (#275).
import { readFileSync } from "node:fs";
import { expect, test } from "vitest";
import {
  type Field,
  isNeeded,
  KINDS,
  offeredKinds,
  shownFields,
} from "./trade";
import { helpOf, tradeWords } from "./tradeWords";

const sheetFile = (path: string) =>
  readFileSync(
    new URL(`../../src/owlfolio/sheet/${path}`, import.meta.url),
    "utf8",
  );

// The app's code of a template type: `Kind.FX_BUY` is `fx_buy`.
const code = (name: string) => name.toLowerCase();

test.each([
  ["Korean", "labels.py"],
  ["English", "labels_en.py"],
])("the nine types' %s words are the template's own", (_, file) => {
  const block = sheetFile(file).match(/^KIND_NAMES[^\n]*\{\n([^}]*)\}/m)?.[1];
  expect(block, `${file} has no KIND_NAMES`).toBeDefined();
  const words = new Map<string, string>();
  for (const [, name = "", word = ""] of (block ?? "").matchAll(
    /Kind\.(\w+): "([^"]+)"/g,
  )) {
    words.set(code(name), word);
  }
  for (const kind of KINDS) {
    const word = words.get(kind);
    expect(word, `${file} names no ${kind}`).toBeDefined();
    // The app offers the template's word for this type, and no other.
    expect(offeredKinds([word as string])).toEqual([
      { kind, word: word as string },
    ]);
  }
});

// One side of a `ROLES` entry, as text.
type Side = string;

// Top-level pieces of `(a, b)`: split at the commas outside any bracket.
function split(text: string): Side[] {
  const parts: Side[] = [];
  let depth = 0;
  let from = 0;
  for (let i = 0; i < text.length; i++) {
    const char = text[i];
    if ("([".includes(char ?? "")) depth++;
    else if (")]".includes(char ?? "")) depth--;
    else if (char === "," && depth === 0) {
      parts.push(text.slice(from, i).trim());
      from = i + 1;
    }
  }
  parts.push(text.slice(from).trim());
  return parts.filter((part) => part !== "");
}

// Whether a type is in one side of an entry. Only the forms `ROLES` uses are
// read, and the meaning of the names in it (`_STOCK`, `_FX`, `_NOT_SPLIT`,
// `CORPORATE`, `SHEET_KINDS`) is checked against their definitions by the test
// below; anything else fails, so a new form is looked at here. `CORPORATE` is
// read as none of the nine types, which holds while they are not corporate.
function inSide(side: Side, kind: string): boolean {
  const source = side;
  let rest = side;
  let found = false;
  const take = (
    pattern: RegExp,
    among: (match: RegExpMatchArray) => boolean,
  ) => {
    rest = rest.replace(pattern, (...args) => {
      const match = args.slice(0, -2) as unknown as RegExpMatchArray;
      if (among(match)) found = true;
      return "";
    });
  };
  // Every type but a split, less one: `tuple(x for x in _NOT_SPLIT if x != Kind.TRANSFER)`.
  take(
    /tuple\(x for x in _NOT_SPLIT if x (?:!=|not in) (Kind\.\w+|CORPORATE)\)/g,
    ([, out = ""]) => kind !== "split" && out !== `Kind.${kind.toUpperCase()}`,
  );
  take(/\*_STOCK/g, () => ["buy", "sell"].includes(kind));
  take(/\*_FX/g, () => ["fx_buy", "fx_sell"].includes(kind));
  take(/\bSHEET_KINDS\b/g, () => true);
  take(/\*?CORPORATE\b/g, () => false);
  take(/Kind\.(\w+)/g, ([, name = ""]) => code(name) === kind);
  const left = rest.replace(/[\s(),*]/g, "");
  expect(left, `ROLES has a form this test does not read: ${source}`).toBe("");
  return found;
}

test("the fields each type shows, and which are needed, are the template's `ROLES`", () => {
  const inputs = sheetFile("sheets/inputs.py");
  // What the names in `ROLES` mean is fixed in `inSide`, so their definitions
  // are checked to be the ones it assumes.
  for (const line of [
    "_STOCK, _FX = (Kind.BUY, Kind.SELL), (Kind.FX_BUY, Kind.FX_SELL)",
    "_NOT_SPLIT = tuple(x for x in SHEET_KINDS if x != Kind.SPLIT)",
  ]) {
    expect(inputs, `inputs.py no longer has: ${line}`).toContain(line);
  }
  expect(sheetFile("sheets/trades.py")).toContain(
    "CORPORATE = (Kind.MERGER, Kind.SPIN_OFF, Kind.DEMERGER)",
  );
  const listed = sheetFile("../trades.py").match(
    /^SHEET_KINDS[^\n]*= \(\n([\s\S]*?)\n\)/m,
  )?.[1];
  for (const kind of KINDS) {
    expect(listed, `SHEET_KINDS lacks ${kind}`).toContain(
      `Kind.${kind.toUpperCase()}`,
    );
  }
  const block = inputs.match(/^ROLES[^\n]*= \{\n([\s\S]*?)\n\}/m)?.[1];
  expect(block, "inputs.py has no ROLES").toBeDefined();
  const lines = (block ?? "")
    .split("\n")
    .filter((line) => !line.trim().startsWith("#"))
    .join("\n");
  const entries = new Map<string, [Side, Side]>();
  for (const part of lines.split(/\n {4}(?=In\.)/)) {
    const named = part.trim().match(/^In\.(\w+): ([\s\S]*?),?$/);
    if (!named) continue;
    const inner = (named[2] ?? "").trim().replace(/^\(([\s\S]*)\)$/, "$1");
    const [needed = "", optional = ""] = split(inner);
    entries.set(named[1] ?? "", [needed, optional]);
  }
  const FIELD_OF: Record<string, Field> = {
    CODE: "code",
    CUR: "currency",
    QTY: "quantity",
    AMOUNT: "amount",
    FEE: "fee",
  };
  for (const [name, field] of Object.entries(FIELD_OF)) {
    const sides = entries.get(name);
    expect(sides, `ROLES has no In.${name}`).toBeDefined();
    const [needed = "", optional = ""] = sides ?? [];
    for (const kind of KINDS) {
      const isNeededThere = inSide(needed, kind);
      const isShownThere = isNeededThere || inSide(optional, kind);
      expect(shownFields(kind).includes(field), `${kind} shows ${field}`).toBe(
        isShownThere,
      );
      if (isShownThere) {
        expect(isNeeded(kind, field), `${kind} needs ${field}`).toBe(
          isNeededThere,
        );
      }
    }
  }
});

// A dict literal `name: ... = {` of the template's label files, as its text.
const block = (file: string, name: string) =>
  sheetFile(file).match(
    new RegExp(`^${name}[^\\n]*= \\{\\n([\\s\\S]*?)\\n\\}`, "m"),
  )?.[1] ?? "";

const FIELDS: Field[] = ["code", "currency", "quantity", "amount", "fee"];

test.each([
  ["ko", "labels.py"],
  ["en", "labels_en.py"],
] as const)(
  "the %s field names and help are the template's",
  (language, file) => {
    const say = tradeWords[language];
    const names = block(file, "FIELD_NAMES");
    for (const field of FIELDS) {
      expect(names, `${file}: ${field}`).toContain(
        `"${field}": "${say.label[field]}"`,
      );
    }
    // Each help line: a type and its (field, help) pairs.
    const helped = new Map<string, Map<string, string>>();
    for (const [, name = "", pairs = ""] of block(file, "FIELD_HELP").matchAll(
      /Kind\.(\w+): \((.*)\),$/gm,
    )) {
      helped.set(
        code(name),
        new Map(
          [...pairs.matchAll(/\("(\w+)", "([^"]+)"\)/g)].map(
            ([, field = "", text = ""]) => [field, text],
          ),
        ),
      );
    }
    for (const kind of KINDS) {
      const lines = helped.get(kind);
      expect(lines, `${file} has no help for ${kind}`).toBeDefined();
      for (const field of FIELDS) {
        const ours = helpOf(say, kind, field);
        const theirs = lines?.get(field);
        // A currency field says "blank is the base" for every type; an exchange
        // names its currency by its label, so says no more of it.
        if (
          field === "currency" ||
          (field === "code" && kind.startsWith("fx_"))
        ) {
          continue;
        }
        // Decided 2026-12-10: a buy's amount says the same as a sell's.
        // Decided 2026-12-10 (#176): a split's quantity leaves out the
        // template's bracket ("병합은 음수", "below 0 for a reverse split"):
        // the app's Split and Reverse split buttons give the sign, and a
        // phone's number pad may have no minus key.
        const same =
          kind === "buy" && field === "amount"
            ? helped.get("sell")?.get("amount")
            : kind === "split" && field === "quantity"
              ? theirs?.replace(
                  / \((?:병합은 음수|below 0 for a reverse split)\)$/,
                  "",
                )
              : theirs;
        expect(ours?.toLowerCase(), `${kind} ${field}`).toBe(
          same?.toLowerCase(),
        );
      }
    }
  },
);
