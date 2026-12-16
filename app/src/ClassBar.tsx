// The holdings screen's class-share bar and its legend (#505), from
// `owl_class_shares`: each a share of total assets, cash among them.
import { formatPercent } from "./format";
import { holdingWords } from "./holdingWords";
import { bandParts } from "./rowPictures";
import type { Language } from "./words";

export function ClassBar({
  language,
  classes,
}: {
  language: Language;
  classes: { name: string; share: number }[];
}) {
  return (
    <div class="class-bar">
      {/* The legend under it says every part; the bar is for the eye. */}
      <svg class="chart" width="100%" height="12" aria-hidden="true">
        {bandParts(classes.map((c) => c.share))}
      </svg>
      <ul>
        {classes.map((c, i) => (
          <li class="entry" key={c.name}>
            <svg class="chart" width="8" height="8" aria-hidden="true">
              <rect class={`share-${i % 4}`} width="100%" height="100%" />
            </svg>
            <span>{c.name}</span>
            <b>{formatPercent(c.share, language)}</b>
          </li>
        ))}
      </ul>
      <p class="quiet">{holdingWords[language].bandNote}</p>
    </div>
  );
}
