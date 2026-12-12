// The saved-rates switch (#181, #182) is the one cell `owl_save_rates`, a
// boolean on the settings sheet, written through the writer's `update`.
import { expect, test } from "vitest";
import contract from "../contract.json" with { type: "json" };
import { openWriter } from "./write";

// A fake Sheets API holding the version (sheet 1, row 3) and the switch (sheet
// 1, J7), answering as Google does: no cell, no values. It keeps what a `RAW`
// write sends, unchanged.
class Switch {
  cell: unknown = true;
  named = true; // whether the sheet has the switch's name
  puts: { address: string; value: unknown }[] = [];
  // Runs after the write lands, before the read-back: another writer.
  afterWrite?: () => void;

  fetch = async (url: string, init: RequestInit): Promise<Response> => {
    const method = init.method ?? "GET";
    if (method === "PUT") {
      const address = decodeURIComponent(
        (url.split("/values/")[1] ?? "").split("?")[0] ?? "",
      );
      const value = JSON.parse(String(init.body)).values[0][0];
      this.puts.push({ address, value });
      this.cell = value;
      this.afterWrite?.();
      return Response.json({});
    }
    if (!url.includes("/values")) {
      return Response.json({
        namedRanges: [
          {
            name: "owl_contract_version",
            range: { sheetId: 1, startRowIndex: 2, endRowIndex: 3 },
          },
          ...(this.named
            ? [
                {
                  name: "owl_save_rates",
                  range: {
                    sheetId: 1,
                    startRowIndex: 6,
                    endRowIndex: 7,
                    startColumnIndex: 9,
                    endColumnIndex: 10,
                  },
                },
              ]
            : []),
        ],
        sheets: [{ properties: { sheetId: 1, title: "설정" } }],
      });
    }
    const { dataFilters } = JSON.parse(String(init.body));
    return Response.json({
      valueRanges: dataFilters.map(
        ({ gridRange: g }: { gridRange: Record<string, number> }) => ({
          dataFilters: [{ gridRange: g }],
          valueRange: {
            values:
              g.startColumnIndex === 9
                ? this.cell === undefined
                  ? []
                  : [[this.cell]]
                : [[contract.version]],
          },
        }),
      ),
    });
  };
}

const writer = (fake: Switch) =>
  openWriter("sheet-id", () => "token", fake.fetch, {
    sleep: async () => {},
    random: Math.random,
  });

test("the switch cell is written as a boolean when the cell still shows what was read", async () => {
  const fake = new Switch();
  expect(
    await writer(fake).update("owl_save_rates", 0, [true], [false]),
  ).toEqual({ state: "edited", index: 0, row: [false], differs: [] });
  expect(fake.puts).toEqual([{ address: "'설정'!J7:J7", value: false }]);
  expect(fake.cell).toBe(false);
  // And back on.
  expect(
    await writer(fake).update("owl_save_rates", 0, [false], [true]),
  ).toEqual({ state: "edited", index: 0, row: [true], differs: [] });
  expect(fake.cell).toBe(true);
});

test("a cell left empty, which counts as on, is written when it still shows no value", async () => {
  const fake = new Switch();
  fake.cell = undefined;
  expect(
    await writer(fake).update("owl_save_rates", 0, [null], [false]),
  ).toEqual({ state: "edited", index: 0, row: [false], differs: [] });
});

test("a switch changed since the read is not written, and the sheet's value is given", async () => {
  const fake = new Switch();
  // The person turned it off in the sheet after the app read it on.
  fake.cell = false;
  expect(
    await writer(fake).update("owl_save_rates", 0, [true], [false]),
  ).toEqual({ state: "changed", rows: [{ index: 0, cells: [false] }] });
  expect(fake.puts).toEqual([]);
});

test("a sheet without the switch's name writes nothing", async () => {
  const fake = new Switch();
  fake.named = false;
  expect(
    await writer(fake).update("owl_save_rates", 0, [null], [false]),
  ).toEqual({ state: "failed" });
  expect(fake.puts).toEqual([]);
});

test("a write that read back otherwise names the cell", async () => {
  const fake = new Switch();
  fake.afterWrite = () => {
    fake.cell = true;
  };
  expect(
    await writer(fake).update("owl_save_rates", 0, [true], [false]),
  ).toEqual({ state: "edited", index: 0, row: [true], differs: ["J7"] });
});
