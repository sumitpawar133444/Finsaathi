"""Makes the website's web fonts small (design system §11: LCP under 2.5 s on a mid-range phone over 4G).

The sources are the full variable fonts the mobile app bundles (apps/mobile/assets/fonts, SIL OFL 1.1 with no Reserved
Font Names, so subsetting is allowed; the licences ship next to the output). Each font is cut down to the axis ranges
the website uses and to the characters it needs, then saved as WOFF2 in src/assets/fonts:

- Anek Latin (display): weights 500-800, widths 80-92 (the wdth-* utilities). Latin plus the rupee sign.
- Inter (UI text): optical size fixed at 14, weights 400-700. Latin plus the rupee sign.
- Anek Devanagari (Hindi and Marathi, display and text): weights 400-800, widths 80-100. Devanagari only, so English
  pages never download it.

Run after changing the axis ranges or character sets:  python apps/website/scripts/subset_fonts.py  (needs
`pip install "fonttools[woff]"`).
"""

from __future__ import annotations

from io import BytesIO
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

ROOT = Path(__file__).resolve().parents[3]
SOURCE = ROOT / "apps/mobile/assets/fonts"
OUT = ROOT / "apps/website/src/assets/fonts"

# Basic Latin and Latin-1, general punctuation (dashes, quotes, bullet, ellipsis), euro, trademark, minus, arrows,
# the rupee sign, the replacement character.
LATIN = (
    "U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+0304,U+0308,U+0329,U+2000-206F,"
    "U+20AC,U+20B9,U+2122,U+2190-2193,U+2212,U+2215,U+FEFF,U+FFFD"
)
DEVANAGARI = "U+0900-097F,U+1CD0-1CF9,U+200C-200D,U+20B9,U+25CC,U+A8E0-A8FF"

FONTS = [
    ("AnekLatin-Variable.ttf", "anek-latin.woff2", {"wght": (500, 800), "wdth": (80, 92)}, LATIN),
    ("Inter-Variable.ttf", "inter.woff2", {"opsz": 14, "wght": (400, 700)}, LATIN),
    ("AnekDevanagari-Variable.ttf", "anek-devanagari.woff2", {"wght": (400, 800), "wdth": (80, 100)}, DEVANAGARI),
]


def unicodes(ranges: str) -> list[int]:
    points: list[int] = []
    for part in ranges.split(","):
        start, _, end = part.removeprefix("U+").partition("-")
        points.extend(range(int(start, 16), int(end or start, 16) + 1))
    return points


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for source, target, axes, ranges in FONTS:
        instanced = BytesIO()
        instantiateVariableFont(TTFont(SOURCE / source), axes).save(instanced)
        instanced.seek(0)
        font = TTFont(instanced)
        options = subset.Options()
        options.flavor = "woff2"
        options.layout_features = ["*"]
        options.name_IDs = ["*"]
        options.notdef_outline = True
        subsetter = subset.Subsetter(options)
        subsetter.populate(unicodes=unicodes(ranges))
        subsetter.subset(font)
        font.flavor = "woff2"
        font.save(OUT / target)
        print(f"{target}: {(OUT / target).stat().st_size / 1024:.0f} kB")


if __name__ == "__main__":
    main()
