// The saved-rates switch on Settings (#181): one cell in the sheet,
// `owl_save_rates` (#182), read in the batched read and written through the
// writer's `update`, which writes only while the cell still shows what the app
// read. Nothing of it is kept on the phone, so a second phone and a reinstall
// see the sheet's value.
import type { Values } from "./homeFigures";
import type { Value } from "./sheets";
import type { openWriter } from "./write";

const NAME = "owl_save_rates";

// On unless the cell reads false: an empty cell, or a sheet without the name,
// counts as on, which is the app's default (#3).
export function ratesOn(values: Values): boolean {
  const got = values[NAME];
  return !(Array.isArray(got) && got[0]?.[0] === false);
}

// The sheet has no cell for the switch (it was made before #182). False for a
// read that has not asked for it.
export const ratesSwitchMissing = (values: Values) =>
  values[NAME] === "missing";

// What Settings shows of the switch. `on` is the sheet's value as last read;
// `missing`: no cell for it, so it shows on and cannot be changed; `said`: the
// last change did not take (the cell had changed since the read, or the write
// failed), and `on` is then the sheet's current value.
export type RatesView = {
  on: boolean;
  missing?: true;
  said?: "failed" | "changed";
  set: (on: boolean) => void;
};

// What turning the switch came to. `changed`: the cell was not what the app
// showed, nothing written. `busy`: another save held the writer. Anything else
// that did not take is `failed`.
export type SwitchDone =
  | { state: "set" }
  | { state: "changed" }
  | { state: "missing" }
  | { state: "busy" }
  | { state: "other" }
  | { state: "failed" };

export async function setRatesSwitch(
  writer: Pick<ReturnType<typeof openWriter>, "update">,
  values: Values,
  on: boolean,
): Promise<SwitchDone> {
  const got = values[NAME];
  if (got === "missing") return { state: "missing" };
  // The cell as the read gave it: `false` and no value are different cells.
  const shown: Value = (Array.isArray(got) ? got[0]?.[0] : undefined) ?? null;
  try {
    const done = await writer.update(NAME, 0, [shown], [on]);
    switch (done.state) {
      case "edited":
        return done.differs.length === 0
          ? { state: "set" }
          : { state: "failed" };
      case "changed":
        return { state: "changed" };
      case "saving":
        return { state: "busy" };
      case "other":
        return { state: "other" };
      default:
        return { state: "failed" };
    }
  } catch {
    return { state: "failed" };
  }
}
