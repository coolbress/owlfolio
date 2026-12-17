// Heat cells (#503): rows of cells, packed largest first. A cell's width is
// its share of its row's weight, and a row's height follows the row's weight,
// never below what its name and figure need: that least height is in em, so it
// grows with the text. The rows fill the height the map is given, and scroll in
// it when their least heights need more. The weights are ratios for the
// drawing, not money.

export interface HeatCell {
  name: string;
  figure: string;
  weight: number;
  // No tone: a grey cell (no move today, or cash).
  tone?: "up" | "down" | undefined;
  // 0 to 1: how strong the tone is.
  strength?: number;
}

const PER_ROW = 3;
const LEAST_WIDE = 0.26; // of the row

// `last` cells (cash) stay at the end, whatever their weight.
export function rows(cells: HeatCell[], last: HeatCell[] = []) {
  // A weight below 0 (cash owed) has no size: it takes a cell's least.
  const all = [...[...cells].sort((a, b) => b.weight - a.weight), ...last].map(
    (c) => ({ ...c, weight: Math.max(0, c.weight) }),
  );
  const total = all.reduce((sum, c) => sum + c.weight, 0) || 1;
  const packed: HeatCell[][] = [];
  for (let i = 0; i < all.length; i += PER_ROW) {
    packed.push(all.slice(i, i + PER_ROW));
  }
  // No cell alone in the last row: full width would draw a small weight as the
  // largest. It takes one from the row above.
  const [above, end] = packed.slice(-2);
  if (end?.length === 1 && above) end.unshift(...above.splice(-1));
  return packed.map((row) => {
    const weight = row.reduce((sum, c) => sum + c.weight, 0);
    // Each cell has its least width; the rest goes by weight.
    const rest = 1 - LEAST_WIDE * row.length;
    let x = 0;
    const placed = row.map((cell) => {
      const share = weight ? cell.weight / weight : 1 / row.length;
      const width = LEAST_WIDE + rest * share;
      const at = { ...cell, x, width };
      x += width;
      return at;
    });
    return { share: weight / total, cells: placed };
  });
}

// One svg a row, one under the other. A name too long for its cell ends in "…"
// (after two lines where the cell is tall): the picture's text alternative says
// it whole.
export function Heat({
  cells,
  last,
}: {
  cells: HeatCell[];
  last?: HeatCell[];
}) {
  const percent = (n: number) => `${n * 100}%`;
  return (
    // Not a tab stop, though it scrolls: it says nothing to a screen reader.
    <div class="heat" aria-hidden="true" tabIndex={-1}>
      {rows(cells, last).map((row, r) => (
        <svg
          class="chart"
          width="100%"
          style={{ flexGrow: row.share }}
          aria-hidden="true"
          key={r}
        >
          {row.cells.map((c) => (
            <svg
              aria-hidden="true"
              key={c.x}
              x={percent(c.x)}
              width={percent(c.width)}
              height="100%"
            >
              <rect
                class={`heat-cell ${c.tone ?? ""}`.trim()}
                width="100%"
                height="100%"
                fill-opacity={c.tone && 0.2 + 0.35 * (c.strength ?? 0)}
              />
              <foreignObject width="100%" height="100%">
                <div class="heat-text">
                  <span>{c.name}</span>
                  <b>{c.figure}</b>
                </div>
              </foreignObject>
            </svg>
          ))}
        </svg>
      ))}
    </div>
  );
}
