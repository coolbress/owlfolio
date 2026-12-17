// One bar a value from a zero line: a gain to the right, a loss to the left
// (#503). A value the sheet lacks (null) keeps its row and has no bar.

export function Bars({
  values,
  row,
}: {
  values: (number | null)[];
  // The height of one row, in px.
  row: number;
}) {
  const known = values.filter((v) => v !== null);
  const min = Math.min(0, ...known);
  const span = Math.max(0, ...known) - min || 1;
  const zero = (-min / span) * 100;
  return (
    <svg
      class="chart"
      width="100%"
      height={values.length * row}
      // The zero line stands whole at either edge.
      overflow="visible"
      aria-hidden="true"
    >
      {values.map((v, i) =>
        v === null || v === 0 ? null : (
          <rect
            key={i}
            class={`chart-bar ${v > 0 ? "up" : "down"}`}
            x={`${v > 0 ? zero : zero + (v / span) * 100}%`}
            y={i * row + row * 0.2}
            width={`${(Math.abs(v) / span) * 100}%`}
            height={row * 0.6}
          />
        ),
      )}
      <line
        class="chart-grid"
        x1={`${zero}%`}
        x2={`${zero}%`}
        y1="0"
        y2="100%"
      />
    </svg>
  );
}
