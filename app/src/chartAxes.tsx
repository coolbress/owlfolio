// Axes with their labels (#503): grid lines and labels outside, the plot
// inside. The labels are not stretched with the plot, so their text keeps the
// reader's size.
import type { ComponentChildren } from "preact";

// `at` runs from 0 (the left, the bottom) to 1.
export interface Tick {
  at: number;
  text: string;
}

export function Axes({
  across,
  up,
  left,
  height,
  plot,
  children,
}: {
  across: Tick[];
  up: Tick[];
  // The room for the labels at the left, and the whole height, in px.
  left: number;
  height: number;
  // The size the children draw in.
  plot: { width: number; height: number };
  children: ComponentChildren;
}) {
  const bottom = 20; // the labels under the plot
  const tall = height - bottom;
  // The plot lies over the grid as its own element: only there does a CSS
  // width of calc() set what its viewBox is stretched to.
  return (
    <div class="chart-box">
      <svg class="chart" width="100%" height={height} aria-hidden="true">
        {up.map((tick) => {
          const y = tall - tick.at * tall;
          return (
            <g key={tick.text}>
              <line class="chart-grid" x1={left} x2="100%" y1={y} y2={y} />
              <text x={left - 4} y={y} text-anchor="end" dy="0.35em">
                {tick.text}
              </text>
            </g>
          );
        })}
        {across.map((tick) => (
          // at of the plot's width, right of the labels: at*all + left*(1-at).
          <text
            key={tick.text}
            x={`${tick.at * 100}%`}
            dx={left * (1 - tick.at)}
            y={height - 4}
            text-anchor={
              tick.at === 0 ? "start" : tick.at === 1 ? "end" : "middle"
            }
          >
            {tick.text}
          </text>
        ))}
      </svg>
      <svg
        class="chart"
        aria-hidden="true"
        style={{
          position: "absolute",
          top: 0,
          left,
          width: `calc(100% - ${left}px)`,
        }}
        height={tall}
        viewBox={`0 0 ${plot.width} ${plot.height}`}
        preserveAspectRatio="none"
        overflow="visible"
      >
        {children}
      </svg>
    </div>
  );
}
