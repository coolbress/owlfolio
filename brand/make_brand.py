"""Write every owlfolio brand asset: SVG sources and the PNGs rendered from them.

uv run python brand/make_brand.py [--out DIR]

PNGs are rendered by resvg (the `resvg-py` package), which reads no system library
or system font. The wordmark is outlined from the Outfit file in fonts/ with HarfBuzz
(`uharfbuzz`), so no asset needs a font to be shown. Colours, meaning and files are
described in BRAND.md.
"""

import argparse
import math
from pathlib import Path

import resvg_py
import uharfbuzz as hb  # type: ignore[import-untyped]  # the package ships no type information

HERE = Path(__file__).resolve().parent
ASSETS = HERE / "assets"
OUTFIT = HERE / "fonts" / "Outfit-wght.ttf"

NIGHT, AMBER, CREAM, EMBER = "#0B0B0C", "#FFA028", "#FFE2B0", "#C9650C"
WHITE, OFF_WHITE = "#FFFFFF", "#EDEDED"

#: W3C Web Application Manifest: a maskable icon's safe zone is a centred circle
#: whose radius is 40% of the icon's size.
SAFE_RADIUS = 0.4 * 512

HEAD = (
    "M80 100L178 140Q256 120 334 140L432 100L406 210Q438 280 414 344"
    "Q382 438 256 458Q130 438 98 344Q74 280 106 210Z"
)
BROW = "M118 190Q188 172 256 220Q324 172 394 190"
BEAK = "M238 330H274L256 366Z"
EYES = (188, 324)
BARS = ((210, 22), (244, 36), (278, 52))  # (left, height), rising from y=430

#: The small drawing's head. Its points, like the eye centres, are multiples of 16: 1 px at 32 px.
SMALL_HEAD = (
    "M32 48L160 112Q256 80 352 112L480 48L464 208Q496 304 448 384"
    "Q384 480 256 496Q128 480 64 384Q16 304 48 208Z"
)


def donut(cx: int, cy: int, r: int, width: int, gap: int, parts: list[tuple[float, str]]) -> str:
    """An eye: an allocation donut drawn clockwise from twelve o'clock."""
    around = 2 * math.pi * r
    arcs, start = [], 0.0
    for share, colour in parts:
        angles = (start, start + share - gap / around)
        x0, x1 = (f"{cx + r * math.sin(2 * math.pi * a):.1f}" for a in angles)
        y0, y1 = (f"{cy - r * math.cos(2 * math.pi * a):.1f}" for a in angles)
        large = int(angles[1] - angles[0] > 0.5)
        arcs.append(
            f'<path d="M{x0} {y0}A{r} {r} 0 {large} 1 {x1} {y1}" '
            f'fill="none" stroke="{colour}" stroke-width="{width}"/>'
        )
        start += share
    return "".join(arcs)


def circle(cx: int, cy: int, r: int, fill: str) -> str:
    return f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{fill}"/>'


def brow(colour: str) -> str:
    return (
        f'<path d="{BROW}" fill="none" stroke="{colour}" stroke-width="20" '
        'stroke-linecap="round" stroke-linejoin="round"/>'
    )


def beak_and_bars(colour: str) -> str:
    bars = "".join(
        f'<rect x="{x}" y="{430 - h}" width="24" height="{h}" rx="6" fill="{colour}"/>'
        for x, h in BARS
    )
    return f'<path d="{BEAK}" fill="{colour}"/>{bars}'


def owl() -> str:
    """The full drawing on a 512 grid."""
    eyes = "".join(
        circle(cx, 262, 76, NIGHT)
        + donut(cx, 262, 51, 20, 7, [(0.5, CREAM), (0.3, AMBER), (0.2, EMBER)])
        + circle(cx, 262, 16, CREAM)
        for cx in EYES
    )
    return f'<path d="{HEAD}" fill="{AMBER}"/>{eyes}{brow(NIGHT)}{beak_and_bars(NIGHT)}'


def small_owl() -> str:
    """For 48 px and below: larger eyes with two-part donuts, a larger beak, no brow or bars."""
    eyes = "".join(
        circle(cx, 240, 96, NIGHT)
        + donut(cx, 240, 58, 44, 24, [(0.65, CREAM), (0.35, EMBER)])
        + circle(cx, 240, 20, CREAM)
        for cx in (144, 368)
    )
    beak = f'<path d="M208 344H304L256 440Z" fill="{NIGHT}"/>'
    return f'<path d="{SMALL_HEAD}" fill="{AMBER}"/>{eyes}{beak}'


def monochrome_owl() -> str:
    """One colour: only the alpha channel counts, so every dark part is a hole."""
    holes = "".join(circle(cx, 262, 76, "black") for cx in EYES)
    eyes = "".join(
        donut(cx, 262, 51, 20, 12, [(0.5, WHITE), (0.3, WHITE), (0.2, WHITE)])
        + circle(cx, 262, 16, WHITE)
        for cx in EYES
    )
    return (
        f'<mask id="cut"><path d="{HEAD}" fill="white"/>{holes}{brow("black")}'
        f"{beak_and_bars('black')}</mask>"
        f'<rect width="512" height="512" fill="{WHITE}" mask="url(#cut)"/>{eyes}'
    )


def outline(font: hb.Font, glyph: int, scale: float, x: float, baseline: float) -> str:
    """One glyph as SVG path data: font units (y up) placed at (x, baseline)."""
    commands: list[str] = []

    def add(command: str, *units: float) -> None:
        points = zip(units[::2], units[1::2], strict=True)
        placed = (v for px, py in points for v in (x + px * scale, baseline - py * scale))
        commands.append(command + " ".join(f"{v:.1f}".removesuffix(".0") for v in placed))

    # HarfBuzz hands each callback the coordinates, then the unused draw state.
    draw = hb.DrawFuncs()
    draw.set_move_to_func(lambda px, py, _: add("M", px, py))
    draw.set_line_to_func(lambda px, py, _: add("L", px, py))
    draw.set_quadratic_to_func(lambda cx, cy, px, py, _: add("Q", cx, cy, px, py))
    draw.set_cubic_to_func(lambda ax, ay, bx, by, px, py, _: add("C", ax, ay, bx, by, px, py))
    draw.set_close_path_func(lambda _: add("Z"))
    font.draw_glyph(glyph, draw, None)
    return "".join(commands)


def wordmark(x: float, baseline: float, ink: str, accent: str) -> tuple[str, float]:
    """The name as outlines, "owl" in `ink` and "folio" in `accent`, and where it ends."""
    size, tracking = 168, -0.02  # Outfit Bold, letters 2% of the size closer
    font = hb.Font(hb.Face(hb.Blob.from_file_path(str(OUTFIT))))
    font.set_variations({"wght": 700})
    buffer = hb.Buffer()
    buffer.add_str("owlfolio")
    buffer.guess_segment_properties()
    hb.shape(font, buffer, {"liga": False})
    scale, cursor = size / font.face.upem, x
    paths = ["", ""]
    glyphs = zip(buffer.glyph_infos, buffer.glyph_positions, strict=True)
    for index, (info, at) in enumerate(glyphs):
        left, base = cursor + at.x_offset * scale, baseline - at.y_offset * scale
        paths[index >= len("owl")] += outline(font, info.codepoint, scale, left, base)
        cursor += at.x_advance * scale + tracking * size
    body = "".join(
        f'<path fill="{colour}" d="{d}"/>' for colour, d in zip((ink, accent), paths, strict=True)
    )
    return body, cursor - tracking * size


def logo(background: str, ink: str, accent: str) -> tuple[str, int]:
    """The horizontal logo, 400 high: the SVG and its width."""
    words, end = wordmark(410, 252, ink, accent)
    width = round(end) + 94  # as much room on the right as left of the owl's ear tip
    source = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} 400" '
        f'width="{width}" height="400"><rect width="{width}" height="400" fill="{background}"/>'
        f"{place(0.68, 40, 26, owl())}{words}</svg>\n"
    )
    return source, width


def svg(body: str, background: str = "", corner: int = 0) -> str:
    if background:
        rx = f' rx="{corner}"' if corner else ""
        body = f'<rect width="512" height="512"{rx} fill="{background}"/>{body}'
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512" '
        f'width="512" height="512">{body}</svg>\n'
    )


def place(scale: float, dx: int, dy: int, body: str) -> str:
    return f'<g transform="translate({dx} {dy}) scale({scale})">{body}</g>'


def png(source: str, size: int) -> bytes:
    return bytes(resvg_py.svg_to_bytes(svg_string=source, width=size, skip_system_fonts=True))


def check_safe_zone(body: str) -> None:
    """Fail if any pixel of `body`, on the 512 grid, falls outside the maskable safe zone."""
    outside = (
        '<mask id="outside"><rect width="512" height="512" fill="white"/>'
        f'<circle cx="256" cy="256" r="{SAFE_RADIUS}" fill="black"/></mask>'
        f'<g mask="url(#outside)">{body}</g>'
    )
    if png(svg(outside), 512) != png(svg(""), 512):
        raise ValueError(f"the owl leaves the maskable safe zone (radius {SAFE_RADIUS} of 512)")


def build() -> dict[str, bytes]:
    """Every asset by file name."""
    maskable = place(0.76, 61, 44, owl())
    monochrome = place(0.76, 61, 44, monochrome_owl())
    check_safe_zone(maskable)
    check_safe_zone(monochrome)
    tile = place(0.84, 41, 46, owl())
    sources = {
        "owlfolio-mark.svg": svg(owl()),
        "icon.svg": svg(tile, NIGHT, corner=112),
        "icon-maskable.svg": svg(maskable, NIGHT),
        "icon-monochrome.svg": svg(monochrome),
        "favicon.svg": svg(small_owl(), NIGHT, corner=96),
    }
    renders = {
        "owlfolio-mark-1024.png": (sources["owlfolio-mark.svg"], 1024),
        "icon-192.png": (sources["icon.svg"], 192),
        "icon-512.png": (sources["icon.svg"], 512),
        "icon-maskable-512.png": (sources["icon-maskable.svg"], 512),
        "icon-monochrome-512.png": (sources["icon-monochrome.svg"], 512),
        # Square and opaque: the phone cuts the corners itself.
        "apple-touch-icon.png": (svg(tile, NIGHT), 180),
        "favicon-32.png": (sources["favicon.svg"], 32),
        "favicon-48.png": (sources["favicon.svg"], 48),
    }
    themes = {"dark": (NIGHT, OFF_WHITE, AMBER), "light": (WHITE, NIGHT, EMBER)}
    for theme, colours in themes.items():
        source, width = logo(*colours)
        sources[f"owlfolio-logo-{theme}.svg"] = source
        renders[f"owlfolio-logo-{theme}.png"] = (source, width)
    files = {name: text.encode() for name, text in sources.items()}
    files |= {name: png(source, size) for name, (source, size) in renders.items()}
    return files


def main() -> None:
    parser = argparse.ArgumentParser(description="Write every owlfolio brand asset.")
    parser.add_argument("--out", type=Path, default=ASSETS, help="default: brand/assets")
    out: Path = parser.parse_args().out
    out.mkdir(parents=True, exist_ok=True)
    files = build()
    for name, data in files.items():
        (out / name).write_bytes(data)
    print(f"wrote {len(files)} files")


if __name__ == "__main__":
    main()
