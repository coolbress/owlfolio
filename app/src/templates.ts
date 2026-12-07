// The blank templates deployed beside the app, and the index that names them
// (scripts/build_templates.py writes both, #159). `appPath` is the path the app
// is served under: pass `import.meta.env.BASE_URL`.

import type { Base } from "./format";
import type { Language } from "./words";

export type Template = {
  lang: Language;
  base: Base;
  file: string;
  contractVersion: number;
  commit: string;
};

const folder = (appPath: string) => `${appPath}templates/`;

export async function loadTemplates(
  appPath: string,
  get: (url: string) => Promise<Response> = fetch,
): Promise<Template[]> {
  const url = `${folder(appPath)}index.json`;
  const response = await get(url);
  if (!response.ok) throw new Error(`${url}: HTTP ${response.status}`);
  const index = (await response.json()) as { templates: Template[] };
  return index.templates;
}

export function templateUrl(
  appPath: string,
  templates: Template[],
  lang: Language,
  base: Base,
): string | undefined {
  const found = templates.find((t) => t.lang === lang && t.base === base);
  return found && `${folder(appPath)}${found.file}`;
}
