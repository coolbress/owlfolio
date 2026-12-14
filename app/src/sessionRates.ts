// Keeping the saved rates and turning their switch (#175, #181): the rates
// Google gave are kept in the sheet after each read, and the switch is
// turned in the sheet. Opened once per sheet by `openSession`, which reads
// `failed`, `said` and `switcher` when it draws, and drops it at sign-out.
// Moved out of session.ts as it was; what it closed over comes in through
// `openRates`' argument.
import type { Values } from "./homeFigures";
import { openRateSaver } from "./rateSave";
import { type RatesView, setRatesSwitch } from "./rateSwitch";
import type { SheetFile } from "./sessionTypes";

export function openRates({
  writer,
  sheetZone,
  signOuts,
  shown,
  reread,
  redraw,
}: {
  writer: ReturnType<NonNullable<SheetFile["write"]>>;
  sheetZone: Parameters<typeof openRateSaver>[0]["zone"];
  // The count of sign-outs now: a write that ends after a sign-out is told
  // nothing.
  signOuts: () => number;
  // The values of the read shown, if any.
  shown: () => Values | undefined;
  // Asks for a read after a save; its `done` ends with that read.
  reread: () => { done: Promise<unknown> } | undefined;
  redraw: () => void;
}) {
  // Keeps the rates Google gave in the sheet after each read (#175), and
  // whether the last one that tried could not: one quiet line on Home.
  let rateKeeper: ReturnType<typeof openRateSaver> | undefined;
  let ratesFailed = false;
  // Turns the saved-rates switch in the sheet (#181), and the sentence the
  // last turn left when it did not take, until the next turn or sign-out.
  let switcher: ((on: boolean) => void) | undefined;
  let ratesSaid: RatesView["said"];
  // After a read that gave values; never waited for, so Home does not wait
  // for it. A save that was running (`busy`) or a sheet of another version
  // leaves the line as it was; nothing to write clears it.
  const keepRates = (values: Values) => {
    const asked = signOuts();
    void rateKeeper?.(values).then((done) => {
      if (asked !== signOuts()) return;
      if (done.state === "busy" || done.state === "other") return;
      const failed = done.state === "failed";
      if (failed === ratesFailed) return;
      ratesFailed = failed;
      redraw();
    });
  };
  const writeRates = writer.rates;
  rateKeeper =
    writeRates &&
    openRateSaver({
      writer: { rates: writeRates },
      zone: sheetZone,
      now: () => new Date(),
    });
  const updateCell = writer.update;
  // A turn under way: a second press meanwhile does nothing.
  let turning = false;
  switcher =
    updateCell &&
    ((on) => {
      const asked = signOuts();
      const values = shown();
      if (!values || turning) return;
      turning = true;
      ratesSaid = undefined;
      void setRatesSwitch({ update: updateCell }, values, on).then(
        async (done) => {
          if (asked !== signOuts()) return;
          if (done.state !== "missing" && done.state !== "busy") {
            // Whatever came of it, the switch shows what the sheet
            // holds: the sentence comes with that value, not before.
            await reread()?.done;
          }
          if (asked !== signOuts()) return;
          turning = false;
          if (done.state === "busy") return;
          ratesSaid =
            done.state === "changed" || done.state === "failed"
              ? done.state
              : undefined;
          redraw();
        },
      );
    });

  return {
    keepRates,
    get switcher() {
      return switcher;
    },
    get failed() {
      return ratesFailed;
    },
    get said() {
      return ratesSaid;
    },
    // A later read shows the sheet's value: the sentence of a turn goes.
    forgetSaid: () => {
      ratesSaid = undefined;
    },
  };
}
