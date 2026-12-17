// A line over evenly spaced values (#503). The app's own SVG: no chart
// library. Coordinates are in the given size, for a parent <svg viewBox>.

// The values from `min` to `max` onto a box, the first at its left edge.
export interface Plot {
  width: number;
  height: number;
  min: number;
  max: number;
}

export function points(values: number[], plot: Plot): string {
  const { width, height, min, max } = plot;
  const step = values.length > 1 ? width / (values.length - 1) : 0;
  const span = max - min || 1;
  return values
    .map((v, i) => `${i * step},${height - ((v - min) / span) * height}`)
    .join(" ");
}

// Its colour is the element's text colour, set by `class`.
export function Line({
  values,
  plot,
  class: tone,
}: {
  values: number[];
  plot: Plot;
  class?: string;
}) {
  return (
    <polyline
      class={`chart-line ${tone ?? ""}`.trim()}
      points={points(values, plot)}
      vector-effect="non-scaling-stroke"
    />
  );
}
