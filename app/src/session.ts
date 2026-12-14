// What this opening of the app knows: the sign-in's token, the language shown
// and the screen. It gives the page what to draw, again after each change.
import contract from "../contract.json" with { type: "json" };
import google from "../google.json" with { type: "json" };
import { type CurrencyView, openCurrency, type Sheet } from "./bases";
import { checkSheet } from "./check";
import { makeSheet } from "./create";
import { deleteTrade } from "./deleteTrade";
import {
  dropDraft,
  type FormKept,
  isKept,
  keepDraft,
  takeDraft,
} from "./draftKept";
import { openDrive } from "./drive";
import { fromKept, startEdit } from "./editForm";
import { openTrade } from "./editTrade";
import { type Found, findSheet } from "./find";
import { type Browser, type Facts, openFrame, type Screen } from "./frame";
import { HOME_NAMES, type Values } from "./homeFigures";
import { chooseLanguage, chosenLanguage, showLanguage } from "./language";
import { openMissing } from "./missing";
import { dropPrice, keepPrice, type PriceKept, takePrice } from "./priceKept";
import { openRateSaver } from "./rateSave";
import {
  type RatesView,
  ratesOn,
  ratesSwitchMissing,
  setRatesSwitch,
} from "./rateSwitch";
import { RATE_NAMES } from "./rates";
import { openReading } from "./reading";
import type { FindView } from "./SheetFinder";
import type { Save, SheetShown } from "./SheetLines";
import { type EditDone, saveEdit } from "./saveEdit";
import { CHECK_NAMES, saidAt, saveTrade, type Writer } from "./saveTrade";
import { openSheet, type Read, type Value } from "./sheets";
import {
  arrivedBack,
  type Failure,
  forgetAccount,
  keptAccount,
  type Leave,
  readAnswer,
  rememberAccount,
  renewSignIn,
  startSignIn,
  stepBack,
} from "./signin";
import { loadTemplates } from "./templates";
import { FORM_NAMES } from "./tradeLists";
import { idOf, TRADE_NAMES, type Unsplit, withoutId } from "./trades";
import { type PriceSave, savePrice } from "./typedPrice";
import { forgetUnsaved, openUnsaved } from "./unsaved";
import type { Language } from "./words";
import { openWriter, sharedRows } from "./write";
import { type Kept, openZone, openZoneAsk, type ZoneAsk } from "./zone";

export type View = {
  language: Language;
  screen: Screen;
  go: (to: Screen) => void;
  // `null` goes back to following the device (#181).
  choose: (language: Language | null) => void;
  // The language chosen on this phone; absent while it follows the device.
  choice?: Language;
  // The signed-in address kept on this phone, for Settings.
  account?: string;
  // The saved-rates switch, as the sheet holds it; absent until the sheet's
  // read has it, and while the sheet cannot be written (#181).
  rates?: RatesView;
  // Absent while the app has no client ID: the button cannot be pressed.
  signIn?: () => void;
  signOut: () => void;
  // Why the last sign-in gave no token.
  failure?: Failure;
  // Away asking Google silently: there is nothing to press.
  waiting?: true;
  // On the base-currency screen only.
  currency?: CurrencyView;
  // There too, when the sheet this phone remembered is in Drive's bin (#328).
  binned?: true;
  // What the app knows of the open sheet (#164), with a way to read it again.
  sheet?: SheetShown;
  // On the find screen only (#184).
  find?: FindView;
  // The question about the sheet's time zone, while one is open (#167).
  zone?: ZoneAsk;
  // The time zone the sheet reads, once read (#176): its "today" is the day the
  // add-a-trade form starts on.
  sheetZone?: string;
  // On the screen a saved trade's form returned to, until the next (#177).
  saved?: true;
  // The same for a trade deleted (#180).
  deleted?: true;
  // The sheet row where a delete left running may have erased another trade.
  erased?: number;
};

type Shown = (type: "pageshow", listener: (e: PageShown) => void) => void;
type PageShown = { persisted: boolean };
// The page's document, told when the app comes back into view.
type Shows = {
  visibilityState: string;
  addEventListener: (type: "visibilitychange", listener: () => void) => void;
};

// The made sheet's ID, kept on this phone until sign-out (#166). Decided
// 2026-12-08: forgotten then, so another account never opens it.
const KEPT = "owlfolio.sheet";

function keptSheet(): string | undefined {
  try {
    return localStorage.getItem(KEPT) ?? undefined;
  } catch {
    return undefined;
  }
}

function keepSheet(id: string | undefined) {
  try {
    if (id) localStorage.setItem(KEPT, id);
    else localStorage.removeItem(KEPT);
  } catch {
    // Storage is blocked: the ID lives as long as this opening.
  }
}

// The sheet and device zones the person kept, said of one sheet's ID (#167).
// Forgotten with the sheet's ID at sign-out.
const KEPT_ZONE = "owlfolio.zone";

function keptZone(): Kept | undefined {
  try {
    return JSON.parse(localStorage.getItem(KEPT_ZONE) ?? "null") ?? undefined;
  } catch {
    return undefined;
  }
}

function keepZone(pair: Kept | undefined) {
  try {
    if (pair) localStorage.setItem(KEPT_ZONE, JSON.stringify(pair));
    else localStorage.removeItem(KEPT_ZONE);
  } catch {
    // Storage is blocked: asked again at the next opening.
  }
}

// The spreadsheet the app opens, and how it is read. With `find`, `id` is the
// remembered sheet, opened only once `find` says so (#184); without it, `id`
// is opened as it is.
export type SheetFile = {
  id: () => string | undefined;
  find?: (
    kept: string | undefined,
    token: () => string | undefined,
  ) => Promise<Found>;
  open?: (
    id: string,
    token: () => string | undefined,
  ) => {
    read: (names: readonly string[]) => Promise<Read>;
  };
  // How a new trade is written (#177): write.ts' writer unless given. A retry
  // that finds its first write finds and edits it too; `check` is the one a
  // few seconds after a save; `fillIds` gives trades typed by hand their IDs
  // (#170) and `splitIds` a copied row its own (#171), and without them none
  // is given; `price` writes a typed price (#174), and without it Home shows
  // no price field; `empty` deletes a trade (#180).
  write?: (
    id: string,
    token: () => string | undefined,
  ) => Writer &
    Pick<ReturnType<typeof openWriter>, "check"> &
    Partial<
      Pick<
        ReturnType<typeof openWriter>,
        "empty" | "fillIds" | "splitIds" | "price" | "rates" | "update"
      >
    >;
};

export function openSession(
  browser: Browser & { addEventListener: Shown; document?: Shows },
  draw: (view: View) => void,
  leave: Leave,
  hasClientId = google.clientId !== "",
  // Without `create`, the sheet is made in the person's Drive.
  sheet: Pick<Sheet, "load"> & Partial<Sheet> = {
    load: () => loadTemplates(import.meta.env.BASE_URL),
  },
  file: SheetFile = {
    id: keptSheet,
    find: (kept, token) => findSheet(kept, openDrive(token)),
  },
) {
  let language = showLanguage();
  let screen: Screen = "start";
  let failure: Failure | undefined;
  // The token and when it ends, in memory only: a reload forgets them.
  let held: { token: string; expiresAt: number } | undefined;
  const token = () => held?.token;
  // The sheet found, picked or made in this opening.
  let chosen: string | undefined;
  const sheetId = () => chosen ?? (file.find ? undefined : file.id());
  // Where the search for the person's sheet stands, this opening: none yet,
  // under way, or what it found but for a sheet to open.
  let search:
    | Exclude<Found, { state: "open" }>
    | { state: "finding" }
    | undefined;
  let signOuts = 0;

  const create: Sheet["create"] =
    sheet.create ??
    ((choice, templates, step) =>
      makeSheet(choice, {
        templates,
        appPath: import.meta.env.BASE_URL,
        drive: openDrive(token),
        check: (id) => checkSheet(id, choice, token),
        zone: (id, device) => openZone(id, token).set(device),
        step,
      }));

  // A sheet made or found is kept and opened: Home shows. Its locale is
  // only read; without one nothing is said (decided 2026-12-08).
  async function makeAndKeep(...args: Parameters<Sheet["create"]>) {
    const asked = signOuts;
    const result = await create(...args);
    // Signed out meanwhile: the sheet is not this phone's to keep.
    if (asked !== signOuts) return result;
    if (result.state === "made") keepAndOpen(result.id);
    // Sheets turned up since the search, restored from the bin: searched
    // again, so the person picks; making them retry would only say so again.
    if (result.state === "several") {
      search = undefined;
      frame.refresh();
    }
    return result;
  }

  function keepAndOpen(id: string) {
    chosen = id;
    keepSheet(id);
    frame.refresh();
  }

  // Looks for the sheet once each opening, and again on a retry. Never the
  // newest of several by itself (decided 2026-12-06).
  function find() {
    if (search || !file.find) return;
    search = { state: "finding" };
    const asked = signOuts;
    void file.find(file.id(), token).then((found) => {
      if (asked !== signOuts) return;
      if (found.state === "open") return keepAndOpen(found.id);
      search = found;
      if (found.state !== "none") return redraw();
      // No sheet: one remembered, now binned or gone, is forgotten, and the
      // base is asked.
      keepSheet(undefined);
      frame.refresh();
    });
  }

  function findView(): FindView | undefined {
    if (!search || search.state === "none") return undefined;
    if (search.state === "finding") return { state: "finding" };
    // A second tap, quick before Home shows, picks nothing: the sheet read
    // and the sheet remembered stay the first one.
    if (search.state === "pick") {
      return {
        ...search,
        pick: (id) => {
          if (!chosen) keepAndOpen(id);
        },
      };
    }
    if (search.state === "signedOut") return { state: "signedOut" };
    return {
      ...search,
      retry: () => {
        search = undefined;
        find();
        redraw();
      },
    };
  }

  // The open sheet's reading, made once there are a sheet and a token.
  let reading: ReturnType<typeof openReading> | undefined;
  // Asks about the sheet's time zone, once the gate has read well (#167).
  let zoning: ReturnType<typeof openZoneAsk> | undefined;
  // The save of a new trade, one writer per sheet: the writer's lock is what
  // keeps two saves from racing for one row (write.ts).
  let saver: Save | undefined;
  // The save of an edited trade, by the same writer, and the trade open to be
  // edited, until its screen is left (#179).
  let editor: NonNullable<SheetShown["edit"]>["save"] | undefined;
  let editing: Omit<NonNullable<SheetShown["edit"]>, "save"> | undefined;
  // Its delete, by the same writer (#180).
  let remover: NonNullable<SheetShown["edit"]>["remove"] | undefined;
  // The form was left by a save or a delete: the screen it returns to says so,
  // and the screen after it does not.
  let left: "saved" | "deleted" | undefined;
  let saidLeft: typeof left;
  // The input sheet's row where a delete may have erased another trade, its
  // form left before the answer: said until the next screen (#180).
  let erased: number | undefined;
  // The last trade saved: once it is asked about as missing, the screen no
  // longer says it saved (#177, decided 2026-12-10).
  let lastSaved: string | undefined;
  // How many times a form's screen has been shown: a save leaves only the form
  // it was pressed on.
  let forms = 0;
  // The form holds input a leave would lose, read by this, and a "back" off
  // it was undone to ask whether to discard it (#177).
  let unsaved = false;
  let formNow: (() => FormKept) | undefined;
  let asking = false;
  // Input kept over a sign-in, put back in the form opened for it; a tapped
  // sign-in's step back is under way, to a page that puts it back itself.
  let restored: FormKept | undefined;
  let backPending = false;
  let fresh = false;
  // A holding's price typed on Home and not saved, as its field tells it, and
  // one kept over a sign-in, given back to Home (#375).
  let priceNow: PriceKept | undefined;
  let restoredPrice: PriceKept | undefined;
  // Saved trades watched until a read holds them (#177), and when the read
  // whose values are shown was asked.
  let missing: ReturnType<typeof openMissing> | undefined;
  let askedAt: number | undefined;
  // Trades typed by hand get their IDs after a read shows the sheet is this
  // app's version (#170): on the opening's read, and on a later one showing a
  // trade without an ID not tried yet (decided 2026-12-13). Tried again on
  // the next read while trouble or a save kept them from being given.
  let giveIds:
    | ((trades: Value[][] | "missing" | undefined) => void)
    | undefined;
  // The IDs, in upper case, that giving found to be a formula's (#179): their
  // trades open read-only. A later one is refused by the save.
  let formulaIds: ReadonlySet<string> = new Set();
  // Rows sharing an ID, as a copied row leaves, are split on a read showing
  // them (#171), once the IDs above are given: one write at a time.
  let splitIds:
    | ((trades: Value[][] | "missing" | undefined) => void)
    | undefined;
  // The copies the last split left below the block or with a formula ID,
  // which the app cannot give a new ID: said with their sheet rows (#373).
  let unsplitRows: Unsplit[] = [];
  // Saves a holding's typed price through the trades' writer, whose one lock
  // keeps a price and a trade from being written at once (#174).
  let pricer: PriceSave | undefined;
  // Keeps the rates Google gave in the sheet after each read (#175), and
  // whether the last one that tried could not: one quiet line on Home.
  let rateKeeper: ReturnType<typeof openRateSaver> | undefined;
  let ratesFailed = false;
  // Turns the saved-rates switch in the sheet (#181), and the sentence the
  // last turn left when it did not take, until the next turn or sign-out.
  let switcher: ((on: boolean) => void) | undefined;
  let ratesSaid: RatesView["said"];
  // After a save that landed, pressed on the form shown as the `form`th.
  // Decided 2026-12-06: it always reads, so what was saved shows.
  async function savedRead(
    done: { said?: unknown; unchecked?: true },
    asked: number,
    form: number,
    as: "saved" | "deleted" = "saved",
  ) {
    const read = reading?.signal("save").done;
    // A sentence, or a check not read, stays on the form, said at once.
    if (done.said || done.unchecked) return;
    // With nothing to say, back to where the form was opened, saying saved
    // (#177), once that read has ended: the screen returned to never shows
    // figures from before the save. Not if the person has left this form
    // meanwhile, or opened another.
    await read;
    if (asked === signOuts && form === forms && frame.leaveForm()) left = as;
  }

  // A trade tapped on Trades, by its row in the read shown (#179).
  function openEdit(index: number) {
    const values = reading?.view().values ?? {};
    const opened = openTrade(values, index, formulaIds);
    if (!opened) return;
    const said = saidAt(values, index);
    editing = { start: startEdit(opened), ...(said && { said }) };
    moved = true;
    frame.go("edit");
  }

  // After a read that gave values; never waited for, so Home does not wait
  // for it. A save that was running (`busy`) or a sheet of another version
  // leaves the line as it was; nothing to write clears it.
  const keepRates = (values: Values) => {
    const asked = signOuts;
    void rateKeeper?.(values).then((done) => {
      if (asked !== signOuts) return;
      if (done.state === "busy" || done.state === "other") return;
      const failed = done.state === "failed";
      if (failed === ratesFailed) return;
      ratesFailed = failed;
      redraw();
    });
  };
  function sheetReading() {
    const id = sheetId();
    if (!id || !held) return undefined;
    if (!saver) {
      const writer = (file.write ?? openWriter)(id, token);
      const checks = (file.open ?? openSheet)(id, token);
      const opening = signOuts;
      const watch = openMissing({
        sheet: id,
        kept: openUnsaved(),
        // "Add it again" saves anew and reads, as every save does.
        save: (row, earlier) => saveTrade(writer, checks, row, earlier),
        check: (ids) => writer.check(ids),
        reread: () => {
          if (opening === signOuts) reading?.signal("save");
        },
        changed: () => {
          if (opening === signOuts) redraw();
        },
      });
      missing = watch;
      let ids: "waiting" | "giving" | "done" = "waiting";
      // Trouble came after IDs were sent: they may have landed unseen.
      let sentUnseen = false;
      // The trades of the last read, for a split once the IDs are given.
      let lastTrades: Value[][] | "missing" | undefined;
      // The trades without an ID at the last try that a read still shows, such
      // as a formula's rows: not tried again until they change, so the
      // writer's lock stays free for a save.
      let tried: string[] = [];
      giveIds = (trades) => {
        if (ids === "giving" || !writer.fillIds) return;
        const without = Array.isArray(trades) ? withoutId(trades) : [];
        tried = tried.filter((row) => without.includes(row));
        if (ids === "done" && tried.length === without.length) return;
        ids = "giving";
        void writer.fillIds().then((done) => {
          const given = done.state === "ided" || done.state === "other";
          ids = given ? "done" : "waiting";
          if (given) tried = without;
          if ("written" in done) sentUnseen = true;
          if (opening !== signOuts || done.state !== "ided") return;
          const rows = Array.isArray(lastTrades) ? lastTrades : [];
          formulaIds = new Set(
            done.formulas.flatMap((index) => idOf(rows[index] ?? []) ?? []),
          );
          // Written, on its row or off it: read, so the screens hold the IDs.
          if (sentUnseen || done.given.length + done.moved.length > 0) {
            sentUnseen = false;
            reading?.signal("save");
          } else splitIds?.(lastTrades);
        });
      };
      // "reread": the read after a split's write, which splits no more, so a
      // copy the sheet keeps sharing is tried on the next read, not at once.
      let splitting: "idle" | "splitting" | "reread" = "idle";
      // The shared rows a split left as they were (a copy changed since the
      // read, below the block, or with a formula ID): not tried again until
      // they change, so the writer's lock stays free for a save.
      let unsplit: string | undefined;
      splitIds = (trades) => {
        lastTrades = trades;
        if (splitting === "reread") {
          splitting = "idle";
          return;
        }
        // Until the IDs are given, the read after them, or their end when
        // none was written, splits.
        const given = !writer.fillIds || ids === "done";
        if (splitting !== "idle" || !given || !writer.splitIds) return;
        const shared = Array.isArray(trades) ? sharedRows(trades) : undefined;
        if (!Array.isArray(trades) || !shared || shared === unsplit) return;
        splitting = "splitting";
        void writer.splitIds(trades).then((done) => {
          const split = done.state === "split";
          if (opening === signOuts && split) {
            unsplitRows = [...done.outside, ...done.formulas].map((index) => ({
              index,
              id: idOf(trades[index] ?? []) ?? "",
              row: done.first + index,
            }));
            redraw();
          }
          const moved = split && done.given.length + done.moved.length > 0;
          // Trouble after the IDs were sent: they may have landed unseen.
          const wrote = moved || "written" in done;
          if (split && !moved) unsplit = shared;
          splitting = wrote ? "reread" : "idle";
          // Written: read, so the screens hold the new IDs and the sentence
          // goes.
          if (opening === signOuts && wrote) reading?.signal("save");
        });
      };
      // The sheet's today: its zone, read now when the question about it has
      // not read it yet.
      const sheetZone = async () => {
        const known = zoning?.zone();
        if (known !== undefined) return known;
        const read = await openZone(id, token).read();
        return read.state === "read" ? read.zone : read;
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
          const asked = signOuts;
          const values = reading?.view().values;
          if (!values || turning) return;
          turning = true;
          ratesSaid = undefined;
          void setRatesSwitch({ update: updateCell }, values, on).then(
            async (done) => {
              if (asked !== signOuts) return;
              if (done.state !== "missing" && done.state !== "busy") {
                // Whatever came of it, the switch shows what the sheet
                // holds: the sentence comes with that value, not before.
                await reading?.signal("save").done;
              }
              if (asked !== signOuts) return;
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
      const typePrice = writer.price;
      pricer =
        typePrice &&
        (async (code, price) => {
          const asked = signOuts;
          const done = await savePrice({
            writer: { price: typePrice },
            values: reading?.view().values ?? {},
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
          if (asked === signOuts && done.state !== "saving") {
            await reading?.signal("save").done;
          }
          return done;
        });
      saver = async (row, earlier) => {
        const asked = signOuts;
        const form = forms;
        const done = await saveTrade(writer, checks, row, earlier);
        if (asked !== signOuts) return done;
        if (done.state === "saved") {
          lastSaved = done.id;
          watch.saved(row, done.id);
          // Input kept for a sign-in and saved since is never put back.
          dropDraft();
        }
        // The first write's row stands: it is read too, so Home and Trades
        // show it without waiting for the next return or pull (#177).
        if (done.state === "kept") reading?.signal("save");
        if (done.state !== "saved") return done;
        await savedRead(done, asked, form);
        return done;
      };
      editor = async (edit) => {
        const asked = signOuts;
        const form = forms;
        const done = await saveEdit(writer, checks, edit).catch(
          (): EditDone => ({ state: "again", why: "failed" }),
        );
        if (asked !== signOuts) return done;
        if (done.state === "saved") {
          lastSaved = done.id;
          watch.edited(done.cells, done.id);
          dropDraft();
          await savedRead(done, asked, form);
        } else if (done.state !== "again" || done.sent) {
          // The sheet is not what the screens show, or may not be: read.
          reading?.signal("save");
        }
        return done;
      };
      const { empty } = writer;
      remover =
        empty &&
        (async (deletion) => {
          const asked = signOuts;
          const form = forms;
          const done = await deleteTrade({ empty }, deletion);
          if (asked !== signOuts) return done;
          // Its form left, no form says it: the screen shown does (#180).
          if (done.state === "moved" && (form !== forms || screen !== "edit")) {
            erased = done.row;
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
            reading?.signal("save");
          }
          return done;
        });
    }
    zoning ??= openZoneAsk({
      api: openZone(id, token),
      id,
      device: () => Intl.DateTimeFormat().resolvedOptions().timeZone,
      kept: keptZone,
      keep: keepZone,
      changed: redraw,
    });
    const sheetRead = (file.open ?? openSheet)(id, token).read;
    reading ??= openReading({
      // A read's values tell of the trades saved before it was asked.
      read: async (names) => {
        const at = Date.now();
        const answer = await sheetRead(names);
        if (answer.state !== "read") return answer;
        askedAt = at;
        // Only a read that gave values: a pull's spinner, or a failed read
        // keeping the last values, gives no IDs (#170).
        giveIds?.(answer.values.owl_trades);
        splitIds?.(answer.values.owl_trades);
        keepRates(answer.values);
        // A later read shows the sheet's value on its own: the sentence of an
        // earlier turn is no longer the news. (The turn's own read ends
        // before its sentence is set.)
        ratesSaid = undefined;
        return answer;
      },
      // The gate is always read; Home's names with it, the add-a-trade
      // form's lists and the trades, on any screen: going to a screen reads
      // nothing, and each read replaces the values and "back" ends at Home.
      names: () => [
        ...HOME_NAMES,
        ...FORM_NAMES,
        ...TRADE_NAMES,
        ...CHECK_NAMES,
        ...RATE_NAMES,
      ],
      // A refusal changes the screen; anything else only what it shows. A
      // sheet of another version is asked nothing.
      changed: () => {
        if (reading?.view().other) return frame.refresh();
        const values = reading?.view().values;
        if (values) void zoning?.check();
        missing?.read(values?.owl_trades, askedAt);
        redraw();
      },
    });
    return reading;
  }

  const facts = (): Facts => {
    if (!held) return { signedIn: false };
    if (!sheetId()) {
      return {
        signedIn: true,
        finding: !!file.find && search?.state !== "none",
      };
    }
    // Until the first read says otherwise, the sheet is taken to be this
    // app's version: Home shows, waiting for its values.
    const other = reading?.view().other;
    const sheetVersion = other ? (other.sheet ?? null) : contract.version;
    return { signedIn: true, sheetVersion, editing: editing !== undefined };
  };

  // Whether this opening is Google's answer, and whether it left to renew.
  let answered = false;
  let waiting = false;
  // The person has gone to another screen since opening.
  let moved = false;
  const currency = openCurrency(
    { load: sheet.load, create: makeAndKeep },
    redraw,
    () => {
      moved = true;
    },
  );

  function readSignIn(fragment: string) {
    answered = true;
    const answer = readAnswer(fragment);
    if ("failed" in answer) {
      failure = answer.failed;
      return;
    }
    held = answer;
    fresh = true;
    // A silent answer is for the account already kept.
    if (answer.silent) return;
    backPending = true;
    // Not awaited: it has no time limit, and the screen does not wait for it.
    // With the address kept, the phone's back is cleared of Google's pages.
    void rememberAccount(answer.token).then((kept) => {
      let went = false;
      if (kept && !moved) stepBack(() => (went = frame.toFirst()));
      // The address is kept now: Settings shows it, also on the page stepped
      // back to.
      if (kept) redraw();
      // The page stepped back to puts the input back.
      if (went) return;
      backPending = false;
      restore();
    });
  }

  // Input kept over a sign-in goes back in the form, opened over Home (#177),
  // once, on the opening Google's answer came to: never on a later Home, nor
  // where the token is one Google refused. After the frame has shown its
  // first screen: it may be showing it now.
  function restore() {
    const id = sheetId();
    if (!id || !fresh || backPending) return;
    fresh = false;
    queueMicrotask(() => {
      // Moved on meanwhile: a kept price is not put back on a later opening.
      if (screen !== "home" || sheetId() !== id) return dropPrice();
      const draft = takeDraft(id);
      restoredPrice = takePrice(id);
      if (draft?.edit) {
        // Over Trades, as it was opened; showing Trades forgets a trade.
        frame.go("trades");
        const start = fromKept(draft.draft, draft.edit);
        editing = { start, restored: true };
        return frame.go("edit");
      }
      restored = draft;
      if (restored) frame.go("add");
      else if (restoredPrice) redraw();
    });
  }

  // The form's input, and a holding's typed price, kept before the app leaves
  // to sign in. False when it could not be: leaving would lose it.
  function keepInput(): boolean {
    const id = sheetId();
    if (!id) return true;
    if (priceNow && !keepPrice(id, priceNow)) return false;
    return !formNow || keepDraft(id, formNow());
  }

  // Asked for by the save's sign-in button (#177): silent where it can be, a
  // silent error showing the start screen's button as at opening; tapped
  // where it cannot.
  function renewForm() {
    if (keepInput() && renewSignIn(leave) !== "leaving") signIn();
  }

  // With no token (#163). Offline, leaving would strand the app on the browser's
  // error page. Never while the form holds input (#177): only a sign-in the
  // person asks for leaves then, the input kept, and a renewal over that same
  // input once kept loses nothing.
  function renew() {
    const lost = formNow ? !isKept(formNow()) : unsaved;
    if (!hasClientId || navigator.onLine === false || lost) return;
    const renewal = renewSignIn(leave);
    waiting = renewal === "leaving";
    if (renewal === "tried") failure = "again";
  }

  function signIn() {
    if (keepInput() && startSignIn(leave)) return;
    // Not leaving: the price stays in its field, and is not put back later.
    dropPrice();
    failure = "failed";
    redraw();
  }

  function signOut() {
    held = undefined;
    failure = undefined;
    reading = undefined;
    saver = undefined;
    editor = undefined;
    remover = undefined;
    editing = undefined;
    formulaIds = new Set();
    pricer = undefined;
    rateKeeper = undefined;
    ratesFailed = false;
    switcher = undefined;
    ratesSaid = undefined;
    missing = undefined;
    giveIds = undefined;
    splitIds = undefined;
    unsplitRows = [];
    zoning?.stop();
    zoning = undefined;
    opened = false;
    signOuts += 1;
    chosen = undefined;
    search = undefined;
    keepSheet(undefined);
    keepZone(undefined);
    dropDraft();
    dropPrice();
    forgetUnsaved();
    restored = undefined;
    priceNow = undefined;
    restoredPrice = undefined;
    forgetAccount();
    frame.refresh();
  }

  function choose(choice: Language | null) {
    language = chooseLanguage(choice);
    redraw();
  }

  function redraw() {
    // The question about the trade says more than "saved", and outlasts it.
    const isLast = (id: string) =>
      id.toUpperCase() === lastSaved?.toUpperCase();
    if (missing?.list().some(({ id }) => isLast(id)) && saidLeft === "saved") {
      saidLeft = undefined;
    }
    const sheetZone = zoning?.zone();
    const findShown = screen === "find" ? findView() : undefined;
    const readValues = reading?.view().values;
    draw({
      language,
      screen,
      go: (to) => {
        moved = true;
        frame.go(to);
      },
      choose,
      ...(chosenLanguage() && { choice: chosenLanguage() as Language }),
      ...(keptAccount() && { account: keptAccount() as string }),
      ...(switcher &&
        readValues?.owl_save_rates !== undefined && {
          rates: {
            on: ratesOn(readValues),
            ...(ratesSwitchMissing(readValues) && { missing: true as const }),
            ...(ratesSaid && { said: ratesSaid }),
            set: switcher,
          },
        }),
      signOut,
      ...(hasClientId && { signIn }),
      ...(failure && { failure }),
      ...(waiting && { waiting }),
      ...(saidLeft && { [saidLeft]: true as const }),
      ...(erased !== undefined && { erased }),
      ...(screen === "currency" && { currency: currency.view(language) }),
      ...(screen === "currency" &&
        search?.state === "none" &&
        search.binned && { binned: true as const }),
      ...(findShown && { find: findShown }),
      ...(reading && {
        sheet: {
          ...reading.view(),
          retry: () => reading?.signal("pull"),
          unsaved: (has: boolean, form?: () => FormKept) => {
            unsaved = has;
            formNow = form;
          },
          ...(hasClientId && { renew: renewForm }),
          ...(screen === "add" && restored && { restored }),
          typed: (kept: PriceKept | undefined) => {
            priceNow = kept;
          },
          ...(screen === "home" && restoredPrice && { restoredPrice }),
          ...(asking && {
            asking: {
              leave: () => {
                asking = false;
                dropDraft(); // discarded, kept or not
                frame.leaveForm();
              },
              stay: () => {
                asking = false;
                redraw();
              },
            },
          }),
          ...(missing?.list().length && { missing }),
          ...(unsplitRows.length > 0 && { unsplit: unsplitRows }),
          ...(pricer && { price: pricer }),
          ...(ratesFailed && { ratesFailed: true as const }),
          ...(editor && {
            open: openEdit,
            ...(screen === "edit" &&
              editing && {
                edit: {
                  ...editing,
                  save: editor,
                  ...(remover && { remove: remover }),
                },
              }),
          }),
          ...(saver && {
            save: saver,
            // A second tap before the step back lands takes no second step,
            // which from Home would leave the app.
            keep: () => {
              if (!left && frame.leaveForm()) left = "saved";
            },
          }),
          // Opened by the file's ID, which is all the app holds of it.
          ...(sheetId() && {
            url: `https://docs.google.com/spreadsheets/d/${encodeURIComponent(sheetId() ?? "")}/edit`,
          }),
        },
      }),
      // A sheet refused after the question was shown is asked nothing.
      ...(!reading?.view().other &&
        zoning?.view() && { zone: zoning.view() as ZoneAsk }),
      ...(!reading?.view().other && sheetZone !== undefined && { sheetZone }),
    });
  }

  // The sheet is read when the app opens on it and when it comes back into
  // view (#164).
  let opened = false;
  function signal(kind: "open" | "return") {
    const sheet = sheetReading();
    if (!sheet || waiting) return;
    if (kind === "open" && opened) return;
    opened = true;
    sheet.signal(kind);
  }

  // Renewal waits for the first screen: until then the history may be stepping
  // back, and leaving would cross that.
  let shown = false;
  const hold = {
    unsaved: () => unsaved,
    ask: () => {
      asking = true;
      redraw();
    },
  };
  const frame = openFrame(
    browser,
    facts,
    readSignIn,
    (next) => {
      screen = next;
      asking = false;
      // A form held for its delete is left unasked: not put back later (#180).
      if (formNow && !unsaved) dropDraft();
      if (next !== "add") restored = undefined;
      if (next !== "edit") editing = undefined;
      if (next !== "home") restoredPrice = undefined;
      missing?.seen();
      saidLeft = left;
      left = undefined;
      erased = undefined;
      if (next === "add" || next === "edit") forms += 1;
      if (!shown && !answered) {
        arrivedBack(); // a page loaded anew there renews just below
        renew();
      }
      shown = true;
      // Not while leaving to renew: this page is going.
      if (next === "currency" && !waiting) currency.open();
      if (next === "find" && !waiting) find();
      redraw();
      signal("open");
      if (next === "home") restore();
    },
    hold,
  );

  // A step back may bring the old page back as it was: nothing opens again.
  browser.addEventListener("pageshow", ({ persisted }) => {
    if (!persisted) return;
    if (!arrivedBack()) return signal("return");
    failure = undefined;
    renew();
    redraw();
  });
  const page = browser.document;
  page?.addEventListener("visibilitychange", () => {
    if (page.visibilityState === "visible") signal("return");
  });

  return { held: () => held };
}
