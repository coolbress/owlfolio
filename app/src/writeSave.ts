// How a new trade is put on the sheet (#168, #183): the check after a save,
// growing a full block, and placing the trade on its row. Opened once per
// writer by `openWriter`, which keeps the lock and the save that holds it.
// Moved out of write.ts as it was; the requests and the clock it closed over
// come in through `openSave`'s arguments.
import contract from "../contract.json" with { type: "json" };
import type { Clock } from "./request";
import type { Value } from "./sheets";
import {
  DAY_COLUMN,
  ID_COLUMN,
  missingIds,
  newId,
  ORDER_COLUMN,
  rowAddress,
  sameId,
  sent,
  takenIds,
  topBlank,
} from "./writeRules";
import { type Grid, type openSheet, Stop, TRADES, width } from "./writeSheet";
import type { Checked, Saved } from "./writeTypes";

// The names beside the trades, on their rows, which stretch with the block
// (#153).
const TRADE_CHECKS = ["owl_trade_checks", "owl_trade_check_levels"] as const;
// Rows tried before a save stops, the trade kept (#168, step 4).
const TRIES = 3;
// Rows added when the block is full (#183).
const GROWTH = 1000;

export function openSave(
  sheet: ReturnType<typeof openSheet>,
  put: (address: string, row: readonly unknown[]) => Promise<void>,
  formatDay: (block: Grid, index: number, day: unknown) => Promise<void>,
  clock: Clock,
) {
  const { base, ask, located, locate, fresh, rowAt } = sheet;

  // The check after a save (#168, step 5): which of these IDs the sheet no
  // longer holds. The caller runs it a few seconds after a save; a missing
  // trade is asked about, never written again by itself.
  async function check(ids: readonly string[]): Promise<Checked> {
    try {
      const { version, trades } = await locate();
      if (!version) return { state: "other", app: contract.version };
      if (!trades) return { state: "failed" };
      const { endRowIndex: _, ...open } = trades;
      const rows = await fresh(version, open);
      if (!Array.isArray(rows)) return rows;
      return { state: "checked", missing: missingIds(ids, rows) };
    } catch (error) {
      return { state: error instanceof Stop ? error.state : "failed" };
    }
  }

  // The block grown by `GROWTH` rows, the module's only row insertion (#183):
  // one `InsertDimension` before the block's last row, in one atomic request,
  // so no trade row moves and what stretches with a range inside it (names,
  // validation, formats, filter) takes the new rows too, as experiment 14 of
  // #157 measured. Its names are then read again: the size the trades' block
  // has now, or the name that did not take the new rows.
  async function grow(block: Grid, size: number): Promise<number | string> {
    const at = block.endRowIndex - 1;
    const rowsOf = async (name: string) => {
      const range = (await located()).named.get(name);
      return range && range.endRowIndex - range.startRowIndex;
    };
    // Another device grew it since this save read the block: a second insertion
    // at the old place would push that device's trade down, so it is not sent.
    // The rows are read again by the caller.
    const current = await rowsOf(TRADES);
    if (current !== undefined && current > size) return current;
    await ask(`${base}:batchUpdate`, {
      method: "POST",
      body: JSON.stringify({
        requests: [
          {
            insertDimension: {
              range: {
                sheetId: block.sheetId,
                dimension: "ROWS",
                startIndex: at,
                endIndex: at + GROWTH,
              },
              inheritFromBefore: true,
            },
          },
        ],
      }),
    });
    const now = await rowsOf(TRADES);
    if (now === undefined || now < size + GROWTH) return TRADES;
    // A name beside the trades that did not stretch would hold rows that no
    // longer match theirs.
    for (const name of TRADE_CHECKS) {
      const rows = await rowsOf(name);
      if (rows !== undefined && rows !== now) return name;
    }
    return now;
  }

  // A new trade, its twelve cells as the save screen gives them: the ID and
  // the Order are this module's (#168, steps 1 to 4).
  async function place(
    trade: readonly Value[],
    sending: { id: string },
    earlier: string | undefined,
  ): Promise<Saved> {
    const { version, trades, title } = await locate();
    if (!version) return { state: "other", app: contract.version };
    if (!trades || title === undefined) return { state: "failed" };
    if (trade.length !== width(trades)) {
      throw new Error("a trade fills each of the block's columns");
    }
    let size = trades.endRowIndex - trades.startRowIndex;
    const { endRowIndex: _, ...open } = trades;
    const skip = new Set<number>();
    // A retry keeps its ID, so a write that landed unseen is found by it.
    let made = earlier ?? "";
    let grown = false;
    for (let tries = 0; tries < TRIES; tries++) {
      const rows = await fresh(version, open);
      if (!Array.isArray(rows)) return rows;
      // Before a retry writes, its ID is looked for (#168, step 6): a timeout
      // may have hidden an update that arrived.
      if (earlier !== undefined) {
        const at = rows.findIndex((row) => sameId(row[ID_COLUMN], earlier));
        if (at >= 0) {
          const id = String(rows[at]?.[ID_COLUMN]);
          return { state: "found", id, index: at };
        }
      }
      const taken = takenIds(rows);
      if (made === "" || taken.has(made.toUpperCase())) {
        made = newId(taken, clock.random);
      }
      const index = topBlank(rows, size, skip);
      if (index === undefined) {
        // Full: grown once, then the rows are read again and the trade goes
        // to the first new one. Growing is no try of the trade's.
        if (grown) return { state: "notGrown", name: TRADES };
        grown = true;
        const now = await grow(trades, size);
        if (typeof now === "string") return { state: "notGrown", name: now };
        size = now;
        tries -= 1;
        continue;
      }
      const row = trade.map((value, c) =>
        c === ID_COLUMN ? made : c === ORDER_COLUMN ? "" : sent(value),
      );
      await formatDay(trades, index, row[DAY_COLUMN]);
      sending.id = made;
      await put(rowAddress({ ...trades, title }, index), row);
      // Read back: this ID and the other cells as sent, or another write won.
      const got = await rowAt(trades, index);
      if (row.every((cell, c) => (got[c] ?? "") === cell)) {
        return { state: "saved", id: made, index, retries: tries };
      }
      skip.add(index);
    }
    return { state: "lost", id: made };
  }

  return { check, place };
}
