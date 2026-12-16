// The place of Home's large pictures (#503): two buttons, the trend and today's
// map, over one panel of a fixed height. The trend is not built yet (#504). The
// map is one cell a holding, sized by the sheet's weight and toned by its move
// today, with cash last; the app adds and divides no money for it.
import { useState } from "preact/hooks";
import { Heat, type HeatCell } from "./chartHeat";
import { formatPercent } from "./format";
import { type Home, ratio } from "./homeFigures";
import { type Language, words } from "./words";

// The move that gives a cell its strongest tone: 3%, up or down.
const STRONGEST = 0.03;

export function ChartPlace({
  language,
  map,
  open = "trend",
}: {
  language: Language;
  // Absent where the sheet lacks a name the map needs.
  map: Home["map"];
  open?: "trend" | "map";
}) {
  const word = words[language];
  const [tab, setTab] = useState(open);
  const button = (name: "trend" | "map", label: string) => (
    <button
      type="button"
      class="chart-tab"
      aria-pressed={tab === name}
      onClick={() => setTab(name)}
    >
      {label}
    </button>
  );
  return (
    <section class="chart-place">
      {button("trend", word.homeTrend)}
      {button("map", word.homeMap)}
      {tab === "trend" ? (
        <p class="quiet">{word.homeSoon}</p>
      ) : map && (map.holdings.length > 0 || map.cash !== undefined) ? (
        <TodayMap language={language} map={map} />
      ) : (
        <p class="quiet">{word.homeNoMap}</p>
      )}
    </section>
  );
}

// Home's tab and the watch screen (#505) draw the same map.
export function TodayMap({
  language,
  map,
}: {
  language: Language;
  map: NonNullable<Home["map"]>;
}) {
  const word = words[language];
  const share = (n: number | null) =>
    n === null ? word.noValue : formatPercent(n, language);
  // The sheet's weight of a holding is its share of the holdings, cash's is its
  // share of total assets. Decided 2026-12-16: for the cells' sizes alone, a
  // holding's weight takes what cash leaves; the words say the sheet's values.
  const held100 = 1 - Math.max(0, map.cash ?? 0);
  // No move (a typed price, no quote), or one that rounds to 0: a grey cell.
  const cells = map.holdings.map((held) => {
    const move = ratio(held.today, language);
    const cell: HeatCell = {
      name: held.name,
      figure: move?.text ?? "",
      weight: (held.weight ?? 0) * held100,
      tone: move?.tone as HeatCell["tone"],
      strength: Math.min(1, Math.abs(held.today ?? 0) / STRONGEST),
    };
    const said = word.mapHeld(share(held.weight), move?.text);
    return { code: held.code, cell, said };
  });
  const cash = map.cash === undefined ? undefined : share(map.cash);
  return (
    <div class="chart-map">
      <Heat
        cells={cells.map((c) => c.cell)}
        last={
          cash === undefined
            ? []
            : [{ name: word.mapCash, figure: cash, weight: map.cash ?? 0 }]
        }
      />
      {/* The picture's figures in words. */}
      <ul class="sr">
        {cells.map(({ code, cell, said }) => (
          <li key={code}>
            {cell.name}: {said}
          </li>
        ))}
        {cash !== undefined && (
          <li>
            {word.mapCash}: {word.mapShare(cash)}
          </li>
        )}
      </ul>
    </div>
  );
}
