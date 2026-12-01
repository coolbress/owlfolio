# owlfolio brand

## Name

**owlfolio** is *owl* + *portfolio*, always written in lower case. In Korean it
is 아울폴리오. The owl stands for a quiet friend that keeps watch over your
assets, at night too.

- "owlfolio — your portfolio, in your own Google Sheet."
- "아울폴리오 — 내 구글 시트에 사는 내 포트폴리오."

No trademark search has been made.

## What the owl says

| Part | Meaning |
| --- | --- |
| Eyes drawn as donut charts | Asset allocation: the owl looks into the portfolio. |
| Three rising bars on the chest | Assets growing. |
| V-shaped brow and outward ear tufts | What makes it read as an owl, not a cat. |
| Amber face on near-black | A night owl, in the colours of the sheet's finance-terminal look. |

## Colours

| Name | Value | Use |
| --- | --- | --- |
| Night | `#0B0B0C` | Background |
| Panel | `#16161A` | Cards and cells |
| Owl Amber | `#FFA028` | Primary colour, accents, logo |
| Cream | `#FFE2B0` | Eyes, light accent |
| Ember | `#C9650C` | Accent on light backgrounds, secondary |
| Up | `#22C55E` | A rise (US convention). Data only. |
| Down | `#EF4444` | A fall (US convention). Data only. |

Up and Down never appear in the logo or in decoration.

## Wordmark and fonts

- The wordmark is **Outfit** Bold (weight 700), letters moved 2% of the type
  size closer, "owl" in `#EDEDED` on Night or in Night on white, "folio" in Owl
  Amber on Night or in Ember on white.
- It is stored as outlines, so showing a logo needs no font.
- The generator reads [`fonts/Outfit-wght.ttf`](fonts/Outfit-wght.ttf), the
  unchanged file from
  [google/fonts](https://github.com/google/fonts/tree/3be84ecb1cb6f259e6766badc72d86fcb28f5232/ofl/outfit)
  under the [SIL Open Font License 1.1](fonts/OFL.txt). Keep the licence beside
  it. Outfit has no `₩` and is for the wordmark only.
- The app's interface uses the phone's system fonts and loads no web font.
  The comparison and the reasons are in the
  [font research note](../docs/research/fonts.md).

## Two drawings

- **Full**, on a 512 grid: every part in the table above.
- **Small**, for 48 px and below: larger eyes with two-part donuts and a larger
  beak, without the brow and the bars. At 32 px those two are about a pixel
  wide and smear into the face. It is used by the favicon only.

## Files

All are in [`assets/`](assets/). Do not edit them by hand.

| File | Use |
| --- | --- |
| `owlfolio-mark.svg`, `owlfolio-mark-1024.png` | The owl alone, no background |
| `icon.svg`, `icon-192.png`, `icon-512.png` | App icon: web app manifest `"purpose": "any"` |
| `icon-maskable.svg`, `icon-maskable-512.png` | Manifest `"purpose": "maskable"` |
| `icon-monochrome.svg`, `icon-monochrome-512.png` | Manifest `"purpose": "monochrome"` |
| `apple-touch-icon.png` | 180 px, square and opaque, for `<link rel="apple-touch-icon">` |
| `favicon.svg`, `favicon-32.png`, `favicon-48.png` | Browser tab (small drawing) |
| `owlfolio-logo-dark.svg`, `owlfolio-logo-dark.png` | Horizontal logo on Night |
| `owlfolio-logo-light.svg`, `owlfolio-logo-light.png` | Horizontal logo on white |

**Maskable safe zone.** The [Web Application Manifest](https://www.w3.org/TR/appmanifest/#icon-masks)
defines it as a centred circle whose radius is 40% of the icon size. The
generator renders the owl with that circle cut out and stops if any pixel is
left.

**Monochrome.** The same specification says that only the alpha channel of such
an icon is used, so every dark part of the owl is a hole. We found no Chrome
documentation saying that Android themed icons use it for an installed web app,
and it has not been tried on a phone. Treat it as ready, not as working.

## Regenerate

```bash
uv sync --locked
uv run python brand/make_brand.py
```

This rewrites every file in `assets/`. To change a drawing, edit
`make_brand.py`, run it, and commit the script with the files. PNGs are rendered
by [resvg](https://github.com/linebender/resvg) through the `resvg-py` package,
and the wordmark is shaped and outlined by HarfBuzz through `uharfbuzz`, so
nothing has to be installed by hand. resvg's README states that results are the
same on all supported platforms. `tests/test_brand.py` fails when the committed
files differ from what the script writes.
