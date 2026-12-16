import { readFileSync } from "node:fs";
import { renderToString } from "preact-render-to-string";
import { expect, test } from "vitest";
import { Area } from "./chartArea";
import { Axes } from "./chartAxes";
import { Bars } from "./chartBars";
import { Heat, rows } from "./chartHeat";
import { Line, points } from "./chartLine";

const plot = { width: 100, height: 50, min: 0, max: 10 };

test("a line puts the least value at the bottom and the most at the top", () => {
  expect(points([0, 5, 10], plot)).toBe("0,50 50,25 100,0");
  // One value, or a flat range, still gives numbers.
  expect(points([3], { ...plot, min: 3, max: 3 })).toBe("0,50");
  expect(renderToString(<Line values={[0, 10]} plot={plot} />)).toContain(
    'points="0,50 100,0"',
  );
});

test("an area closes along the other series, or the bottom", () => {
  expect(renderToString(<Area values={[10, 10]} plot={plot} />)).toContain(
    'points="0,0 100,0 100,50 0,50"',
  );
  expect(
    renderToString(<Area values={[10, 10]} under={[0, 5]} plot={plot} />),
  ).toContain('points="0,0 100,0 100,25 0,50"');
});

test("axes write each label and hold the plot", () => {
  const html = renderToString(
    <Axes
      across={[{ at: 0, text: "2024" }]}
      up={[{ at: 1, text: "1,500만" }]}
      left={3}
      height={200}
      plot={plot}
    >
      <Line values={[0, 10]} plot={plot} />
    </Axes>,
  );
  expect(html).toContain(">2024</text>");
  expect(html).toContain(">1,500만</text>");
  expect(html).toContain('viewBox="0 0 100 50"');
  // The labels' room is in rem, so it grows with the text.
  expect(html).toContain('x1="3rem"');
  expect(html).toContain('overflow="visible"');
});

test("the icons' size and stroke do not reach into a chart", () => {
  const css = readFileSync(new URL("./style.css", import.meta.url), "utf8");
  expect(css).toMatch(/\nsvg:where\(:not\(\.chart, \.chart \*\)\) \{/);
  expect(css).not.toMatch(/\nsvg \{/);
});

test("bars go right for a gain and left for a loss, from one zero line", () => {
  const html = renderToString(<Bars values={[30, -10, 0, null]} row={20} />);
  expect(html).toContain('class="chart-bar up" x="25%"');
  expect(html).toContain('width="75%"');
  expect(html).toContain('class="chart-bar down" x="0%"');
  // Zero and an unknown value draw no bar.
  expect(html.match(/<rect/g)).toHaveLength(2);
});

test("heat cells are packed largest first, cash last, sized by weight", () => {
  const cell = (name: string, weight: number) => ({
    name,
    weight,
    figure: "",
  });
  const [first, second] = rows(
    [cell("b", 0.2), cell("a", 0.5), cell("d", 0.05), cell("c", 0.1)],
    280,
    [cell("cash", 0.15)],
  );
  expect(first?.cells.map((c) => c.name)).toEqual(["a", "b", "c"]);
  expect(second?.cells.map((c) => c.name)).toEqual(["d", "cash"]);
  expect(first?.cells[0]?.width).toBeGreaterThan(first?.cells[1]?.width ?? 1);
  expect(first?.height).toBeGreaterThan(second?.height ?? 1000);
});

test("no cell is alone in the last row, and a negative weight counts as 0", () => {
  const cell = (name: string, weight: number) => ({
    name,
    weight,
    figure: "",
  });
  const six = ["a", "b", "c", "d", "e", "f"].map((n) => cell(n, 0.165));
  expect(
    rows(six, 280, [cell("cash", 0.01)]).map((r) => r.cells.length),
  ).toEqual([3, 2, 2]);
  const [only] = rows([cell("a", 0.05)], 100, [cell("cash", -0.1)]);
  expect(only?.height).toBe(100);
  expect(only?.cells.map((c) => c.width > 0)).toEqual([true, true]);
});

test("a heat cell keeps room for its text and shows its tone", () => {
  const html = renderToString(
    <Heat
      cells={[
        { name: "a", figure: "-2%", weight: 1, tone: "down", strength: 1 },
      ]}
      height={100}
    />,
  );
  // The least height is in em: it grows with the text.
  expect(html).toContain("height:max(100px, 4.6em)");
  expect(html).toContain('class="heat-cell down"');
  expect(html).toContain('fill-opacity="0.55"');
  expect(html).toContain("<span>a</span><b>-2%</b>");
});

// Decided 2026-12-16 (#503).
test("an amount takes the text colour only where its rate shows", () => {
  const css = readFileSync(new URL("./style.css", import.meta.url), "utf8");
  expect(css).toMatch(
    /@container \(min-width: 8\.01rem\) \{\s*\.cell \.rate:is\(\.up, \.down\) ~ span \{\s*color: inherit;/,
  );
});
