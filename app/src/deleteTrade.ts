// The delete step of an opened trade (#180), with no screen: its row goes to
// write.ts' `empty`, which clears it only while it is still what the app
// showed.
import { type Opened, openRow } from "./editTrade";
import type { Done } from "./saveTrade";
import type { Value } from "./sheets";
import type { Edited, openWriter } from "./write";

export type Deletion = {
  id: string;
  // The twelve cells the trade opened with.
  shown: readonly Value[];
  // An earlier try ended in trouble, and may have landed unseen.
  sent?: true;
};

export type DeleteDone =
  | { state: "deleted" }
  // The row is no longer what the app showed: nothing deleted.
  | { state: "changed"; now: Opened }
  | Extract<
      Edited,
      { state: "gone" | "shared" | "outside" | "formula" | "other" | "moved" }
    >
  // Not deleted, or not known to be: `sent` when it may have been.
  | {
      state: "again";
      why: Extract<Done, { state: "again" }>["why"];
      sent?: true;
    };

export async function deleteTrade(
  writer: Pick<ReturnType<typeof openWriter>, "empty">,
  { id, shown, sent }: Deletion,
): Promise<DeleteDone> {
  const done = await writer.empty(id, shown);
  switch (done.state) {
    // No row holds the ID any more. What the emptied row holds by now
    // (`differs`) is another's: a trade sorted there, or one typed since.
    case "edited":
      return { state: "deleted" };
    case "gone":
      return sent ? { state: "deleted" } : done;
    case "changed": {
      const [now, other] = done.rows;
      return {
        state: "changed",
        now: openRow(now?.cells ?? [], other && "shared"),
      };
    }
    case "shared":
    case "outside":
    case "formula":
    case "other":
    case "moved":
      return done;
    default:
      return {
        state: "again",
        why: done.state,
        ...((sent || "written" in done) && { sent: true as const }),
      };
  }
}
