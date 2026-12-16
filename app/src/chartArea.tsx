// The filled area between two series of the same length, or down to the
// plot's bottom when there is one (#503).
import { type Plot, points } from "./chartLine";

export function Area({
  values,
  under,
  plot,
}: {
  values: number[];
  under?: number[];
  plot: Plot;
}) {
  const floor = under ?? values.map(() => plot.min);
  // The lower series is walked back from right to left, to close the shape.
  const back = points(floor, plot).split(" ").reverse().join(" ");
  return (
    <polygon class="chart-area" points={`${points(values, plot)} ${back}`} />
  );
}
