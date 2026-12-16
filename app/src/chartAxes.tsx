// Axes with their labels (#503): grid lines and labels outside, the plot
// inside. The labels are not stretched with the plot, so their text keeps the
// reader's size, and the room for them grows with it (rem, em).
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
  // The room for the labels at the left, in rem.
  left: number;
  // The plot's height, in px; the labels under it come on top of this.
  height: number;
  // The size the children draw in.
  plot: { width: number; height: number };
  children: ComponentChildren;
}) {
  const edge = `${left}rem`;
  // The plot lies over the grid as its own element: only there does a CSS
  // width of calc() set what its viewBox is stretched to.
  return (
    <div class="chart-box">
      <svg
        class="chart"
        width="100%"
        style={{ height: `calc(${height}px + 1.5em)` }}
        // The top label stands half above its line.
        overflow="visible"
        aria-hidden="true"
      >
        {up.map((tick) => {
          const y = height - tick.at * height;
          return (
            <g key={tick.at}>
              <line class="chart-grid" x1={edge} x2="100%" y1={y} y2={y} />
              <text x={edge} dx="-0.3em" y={y} text-anchor="end" dy="0.35em">
                {tick.text}
              </text>
            </g>
          );
        })}
        {across.map((tick) => (
          // at of the plot's width, right of the labels: at*all + left*(1-at).
          <text
            key={tick.at}
            x={`${tick.at * 100}%`}
            dx={`${left * (1 - tick.at)}rem`}
            y={height}
            dy="1.2em"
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
          left: edge,
          width: `calc(100% - ${edge})`,
        }}
        height={height}
        viewBox={`0 0 ${plot.width} ${plot.height}`}
        preserveAspectRatio="none"
        overflow="visible"
      >
        {children}
      </svg>
    </div>
  );
}
