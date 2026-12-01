# Fonts for the wordmark and the app

Researched 2026-12-01.

## Choice

- **Wordmark:** Outfit Bold, converted to outlines.
- **App interface:** the phone's system fonts. No web font, not even one for
  numbers.

The owner picked this from three previews on 2026-12-01.

It replaces Avenir Next in the prototype's logos, which may not be
redistributed.

## Criteria

1. Licence: free to redistribute (SIL Open Font License, OFL).
2. Readability at small sizes (12 to 16 px).
3. Korean and Latin harmony, since the app is in both.
4. Tabular numbers (every digit the same width), so amounts line up.
5. File size for a web app.
6. For the wordmark, how well it sits beside the owl.

## Licences

All six candidates are under the SIL Open Font License 1.1.

| Font | Licence source | Reserved Font Name in its copyright line |
| --- | --- | --- |
| Pretendard 1.309 | [LICENSE, v1.3.9](https://github.com/orioncactus/pretendard/blob/v1.3.9/LICENSE) | Pretendard |
| Noto Sans KR 2.004 | [OFL.txt](https://github.com/google/fonts/blob/3be84ecb1cb6f259e6766badc72d86fcb28f5232/ofl/notosanskr/OFL.txt) | Source |
| Inter 4.001 | [OFL.txt](https://github.com/google/fonts/blob/3be84ecb1cb6f259e6766badc72d86fcb28f5232/ofl/inter/OFL.txt) | none |
| Manrope 4.505 | [OFL.txt](https://github.com/google/fonts/blob/3be84ecb1cb6f259e6766badc72d86fcb28f5232/ofl/manrope/OFL.txt) | none |
| Nunito 3.602 | [OFL.txt](https://github.com/google/fonts/blob/3be84ecb1cb6f259e6766badc72d86fcb28f5232/ofl/nunito/OFL.txt) | none |
| Outfit 1.100 | [OFL.txt](https://github.com/google/fonts/blob/3be84ecb1cb6f259e6766badc72d86fcb28f5232/ofl/outfit/OFL.txt) | none |

From the [OFL FAQ](https://openfontlicense.org/ofl-faq/) (version
1.1-update8):

- FAQ 1.1 permits logos and other graphics made with an OFL font, and 1.1.1 says
  this does not put the artwork under the OFL.
- FAQ 2.6 says subsetting a web font is modification, and 2.2 that a change of
  format normally is too: a modified version may not use a Reserved Font Name.
  So a subset of Pretendard that we cut ourselves would need another name.

The repository holds one font file, Outfit, unchanged, with its licence beside
it in [`brand/fonts/`](../../brand/fonts/).

## Measurements

Taken from the variable TTF files: Pretendard from its
[v1.3.9 release](https://github.com/orioncactus/pretendard/releases/tag/v1.3.9),
the others from
[google/fonts at 3be84ec](https://github.com/google/fonts/tree/3be84ecb1cb6f259e6766badc72d86fcb28f5232/ofl).
Tool: fontTools 4.69.1 with brotli 1.2.1; the measuring script is not kept in
the repository.

- Hangul: how many of the 11,172 syllables U+AC00 to U+D7A3 are in the font.
- Tabular digits: whether the ten digits share one width by default, or only
  with the `tnum` feature.
- WOFF2 sizes in KiB, keeping the variable weight axis. *Latin* is U+0020–007E,
  U+00A0–00FF and common punctuation with `₩` and `€`. *Latin + 2,350* adds the
  Hangul syllables of KS X 1001. Subsets kept only the `kern`, `tnum`, `ccmp`,
  `locl`, `mark`, `mkmk` and `calt` features.

| Font | Hangul | Tabular digits | x-height / em | Latin | Latin + 2,350 | Whole font |
| --- | --- | --- | --- | --- | --- | --- |
| Pretendard | 11,172 | with `tnum` | 0.530 | 31 | 425 | 2,010 |
| Noto Sans KR | 11,172 | by default | 0.543 | 24 | 272 | 3,817 |
| Inter | 0 | with `tnum` | 0.546 | 54 | n/a | 342 |
| Manrope | 0 | with `tnum` | 0.540 | 21 | n/a | 53 |
| Nunito | 0 | by default | 0.484 | 32 | n/a | 99 |
| Outfit | 0 | with `tnum` | 0.460 | 27 | n/a | 44 |

Outfit has no `₩`. Pretendard is
[designed on Inter, Source Han Sans and M PLUS 1p](https://github.com/orioncactus/pretendard/blob/v1.3.9/packages/pretendard/docs/en/README.md).
Pretendard also ships a "dynamic subset" that downloads only the pieces a page
uses; its transfer size was not measured.

## Wordmark

All six drew "owlfolio" at weight 700, and sample text at 12, 16 and 24 px, with
HarfBuzz and resvg. The judgements below are one reader's, by eye, on those
renders; no user test was made.

| Font | Judgement | Shown to the owner |
| --- | --- | --- |
| Outfit | Geometric, heavy; its round `o` echoes the donut eyes. | Yes (A), **picked** |
| Nunito | Rounded ends, friendliest; may read as too light-hearted for money. | Yes (B) |
| Pretendard | Calm and neutral, one family for Korean and Latin; least distinctive. | Yes (C) |
| Inter | Nearly the same wordmark as Pretendard, without Hangul. | No |
| Manrope | The thinnest of the six at 12 px regular. | No |
| Noto Sans KR | Plain as a wordmark; the largest file. | No |

Outfit's lack of Hangul and `₩` and its low x-height count against it for body
text, not for a fixed eight-letter wordmark. A Korean wordmark, if one is ever
drawn, needs another font.

## App interface

**System fonts, no web font.** Suggested CSS, with `<html lang>` set to the
language shown:

```css
font-family: system-ui, sans-serif;
font-variant-numeric: tabular-nums;
```

- Nothing to download, which serves "easy and fast to use" (the project map,
  [#3](https://github.com/coolbress/owlfolio/issues/3)).
- The Android Open Source Project's
  [fonts.xml](https://android.googlesource.com/platform/frameworks/base/+/refs/heads/main/data/fonts/fonts.xml)
  sets `sans-serif` to Roboto and has a Noto Sans CJK family for `lang="ko"`.
- A web font only for numbers is not needed there: in the Roboto file from
  google/fonts (same commit as above,
  [OFL.txt](https://github.com/google/fonts/blob/3be84ecb1cb6f259e6766badc72d86fcb28f5232/ofl/roboto/OFL.txt))
  the ten digits already share one width.

What is lost: the app looks different from device to device. If one look
everywhere matters more later, Pretendard with its dynamic subset is the
candidate.

**Not verified:** nothing was tried on a phone. The Roboto measured is the
google/fonts file, not one taken from a device, and a phone maker may replace
the system fonts. The previews of the app screen were drawn on a computer with
Roboto and Noto Sans KR standing in for them.
