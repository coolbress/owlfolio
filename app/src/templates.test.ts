import { expect, test } from "vitest";
import config from "../vite.config";
import { loadTemplates, type Template, templateUrl } from "./templates";

const korean: Template = {
  lang: "ko",
  base: "KRW",
  file: "owlfolio-ko-KRW.xlsx",
  contractVersion: 8,
  commit: "abc123",
};

test("the app is built for the Pages project path", () => {
  expect(config).toMatchObject({ base: "/owlfolio/" });
});

test("the index and the file it names are under the app's path", async () => {
  const asked: string[] = [];
  const templates = await loadTemplates("/owlfolio/", async (url) => {
    asked.push(String(url));
    return Response.json({ templates: [korean] });
  });
  expect(asked).toEqual(["/owlfolio/templates/index.json"]);
  expect(templateUrl("/owlfolio/", templates, "ko", "KRW")).toBe(
    "/owlfolio/templates/owlfolio-ko-KRW.xlsx",
  );
});

test("a language and base the index does not name have no file", () => {
  expect(templateUrl("/owlfolio/", [korean], "ko", "USD")).toBeUndefined();
  expect(templateUrl("/owlfolio/", [korean], "en", "KRW")).toBeUndefined();
});

test("an index that cannot be read is an error, not an empty list", async () => {
  const missing = async () => new Response("", { status: 404 });
  await expect(loadTemplates("/owlfolio/", missing)).rejects.toThrow("404");
});
