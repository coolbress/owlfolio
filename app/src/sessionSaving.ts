// Saving, editing and deleting a trade, and saving a holding's typed price
// (#174, #177, #179, #180): each goes through the one writer, and after it
// the sheet is read again, the form left and the missing-trade watch told.
// Opened once per sheet by `openSession`, which hands the four to the page.
// Moved out of session.ts as it was; what it closed over comes in through
// `openSaving`'s argument.
import { deleteTrade } from "./deleteTrade";
import { dropDraft } from "./draftKept";
import type { Screen } from "./frame";
import type { Values } from "./homeFigures";
import type { openMissing } from "./missing";
import { dropPrice } from "./priceKept";
import type { Save, SheetShown } from "./SheetLines";
import { type EditDone, saveEdit } from "./saveEdit";
import { saveTrade } from "./saveTrade";
import type { SheetFile } from "./sessionTypes";
import { type PriceSave, savePrice } from "./typedPrice";

export function openSaving({
  writer,
  checks,
  watch,
  sheetZone,
  signOuts,
  forms,
  screen,
  shown,
  reread,
  redraw,
  leaveForm,
  setLastSaved,
  setLeft,
  setErased,
}: {
  writer: ReturnType<NonNullable<SheetFile["write"]>>;
  checks: Parameters<typeof saveTrade>[1];
  watch: ReturnType<typeof openMissing>;
  sheetZone: Parameters<typeof savePrice>[0]["zone"];
  // The count of sign-outs now: a write that ends after a sign-out is told
  // nothing.
  signOuts: () => number;
  // How many times a form's screen has been shown, now.
  forms: () => number;
  screen: () => Screen;
  // The values of the read shown, if any.
  shown: () => Values | undefined;
  // Asks for a read after a save; its `done` ends with that read.
  reread: () => { done: Promise<unknown> } | undefined;
  redraw: () => void;
  // Steps back off the form, false when there is no form to leave.
  leaveForm: () => boolean;
  setLastSaved: (id: string) => void;
  setLeft: (as: "saved" | "deleted") => void;
  setErased: (row: number) => void;
}) {
  // After a save that landed, pressed on the form shown as the `form`th.
  // Decided 2026-12-06: it always reads, so what was saved shows.
  async function savedRead(
    done: { said?: unknown; unchecked?: true },
    asked: number,
    form: number,
    as: "saved" | "deleted" = "saved",
  ) {
    const read = reread()?.done;
    // A sentence, or a check not read, stays on the form, said at once.
    if (done.said || done.unchecked) return;
    // With nothing to say, back to where the form was opened, saying saved
    // (#177), once that read has ended: the screen returned to never shows
    // figures from before the save. Not if the person has left this form
    // meanwhile, or opened another.
    await read;
    if (asked === signOuts() && form === forms() && leaveForm()) setLeft(as);
  }
  const typePrice = writer.price;
  const pricer: PriceSave | undefined =
    typePrice &&
    (async (code, price) => {
      const asked = signOuts();
      const done = await savePrice({
        writer: { price: typePrice },
        values: shown() ?? {},
        code,
        price,
        // The sheet's today is the price's day: its zone, read now when
        // the question about it has not read it yet.
        zone: sheetZone,
        now: new Date(),
      });
      // A price kept for a sign-in and saved since is never put back.
      if (done.state === "saved" || done.state === "cleared") dropPrice();
      // Written, maybe, or changed on the sheet: Home shows it as it is.
      if (asked === signOuts() && done.state !== "saving") {
        await reread()?.done;
      }
      return done;
    });
  const saver: Save = async (row, earlier) => {
    const asked = signOuts();
    const form = forms();
    const done = await saveTrade(writer, checks, row, earlier);
    if (asked !== signOuts()) return done;
    if (done.state === "saved") {
      setLastSaved(done.id);
      watch.saved(row, done.id);
      // Input kept for a sign-in and saved since is never put back.
      dropDraft();
    }
    // The first write's row stands: it is read too, so Home and Trades
    // show it without waiting for the next return or pull (#177).
    if (done.state === "kept") reread();
    if (done.state !== "saved") return done;
    await savedRead(done, asked, form);
    return done;
  };
  const editor: NonNullable<SheetShown["edit"]>["save"] = async (edit) => {
    const asked = signOuts();
    const form = forms();
    const done = await saveEdit(writer, checks, edit).catch(
      (): EditDone => ({ state: "again", why: "failed" }),
    );
    if (asked !== signOuts()) return done;
    if (done.state === "saved") {
      setLastSaved(done.id);
      watch.edited(done.cells, done.id);
      dropDraft();
      await savedRead(done, asked, form);
    } else if (done.state !== "again" || done.sent) {
      // The sheet is not what the screens show, or may not be: read.
      reread();
    }
    return done;
  };
  const { empty } = writer;
  const remover: NonNullable<SheetShown["edit"]>["remove"] | undefined =
    empty &&
    (async (deletion) => {
      const asked = signOuts();
      const form = forms();
      const done = await deleteTrade({ empty }, deletion);
      if (asked !== signOuts()) return done;
      // Its form left, no form says it: the screen shown does (#180).
      if (done.state === "moved" && (form !== forms() || screen() !== "edit")) {
        setErased(done.row);
        redraw();
      }
      const { state } = done;
      const sent = state === "again" && done.sent;
      // Gone, or perhaps gone, as the person asked: never asked about.
      if (state === "deleted" || state === "gone" || sent) {
        watch.deleted(deletion.id);
      }
      if (state === "deleted") {
        dropDraft();
        await savedRead({}, asked, form, "deleted");
      } else if (state !== "again" || sent) {
        reread();
      }
      return done;
    });

  return { pricer, saver, editor, remover };
}
