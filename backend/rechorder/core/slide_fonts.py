"""Offline font measurement for the 960 × 540 point presentation canvas."""

import os
import sys
import unicodedata
from functools import lru_cache
from pathlib import Path

from pdfminer.fontmetrics import FONT_METRICS
from PIL import ImageFont

from rechorder.core.models import Theme

# Only resolve known local filenames. A saved theme can contain any family name.
FONT_FILES = {
    "Arial": "arial.ttf",
    "Arial Black": "ariblk.ttf",
    "Arial Narrow": "arialn.ttf",
    "Calibri": "calibri.ttf",
    "Courier New": "cour.ttf",
    "Georgia": "georgia.ttf",
    "Impact": "impact.ttf",
    "Tahoma": "tahoma.ttf",
    "Times New Roman": "times.ttf",
    "Trebuchet MS": "trebuc.ttf",
    "Verdana": "verdana.ttf",
}


def font_directories() -> list[Path]:
    if sys.platform == "darwin":
        return [
            Path.home() / "Library/Fonts",
            Path("/Library/Fonts"),
            Path("/System/Library/Fonts/Supplemental"),
        ]
    if sys.platform == "win32":
        return [
            Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData/Local"))
            / "Microsoft/Windows/Fonts",
            Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts",
        ]
    return [
        Path.home() / ".local/share/fonts",
        Path("/usr/share/fonts/truetype/msttcorefonts"),
        Path("/usr/local/share/fonts"),
    ]


@lru_cache(maxsize=32)
def installed_font(family: str) -> ImageFont.FreeTypeFont | None:
    if family not in FONT_FILES:
        return None
    for directory in font_directories():
        for filename in (f"{family}.ttf", FONT_FILES[family], family.replace(" ", "_") + ".ttf"):
            path = directory / filename
            if path.is_file():
                try:
                    return ImageFont.truetype(str(path), 1000, layout_engine=ImageFont.Layout.BASIC)
                except OSError:
                    continue
    return None


@lru_cache(maxsize=32)
def layout_font(family: str) -> ImageFont.FreeTypeFont | None:
    """Use the same fallback for layout and PDF, preserving editable font names."""
    exact = installed_font(family)
    if exact is not None or os.environ.get("RECHORDER_LIBERATION_FALLBACK") != "1":
        return exact
    variant = {"Arial": "Sans", "Courier New": "Mono", "Times New Roman": "Serif"}.get(family)
    if variant:
        path = Path(f"/usr/share/fonts/liberation-{variant.lower()}/Liberation{variant}-Regular.ttf")
        if path.is_file():
            try:
                return ImageFont.truetype(str(path), 1000, layout_engine=ImageFont.Layout.BASIC)
            except OSError:
                pass
    return None


@lru_cache(maxsize=8192)
def advance(family: str, char: str) -> int:
    # Cache glyph advances, never entire lines of lyrics.
    if unicodedata.combining(char):
        return 0
    font = layout_font(family)
    if font:
        return round(font.getlength(char))
    if family == "Courier New":
        return 600
    face = "Times-Roman" if family == "Times New Roman" else "Helvetica"
    width = FONT_METRICS[face][1].get(char, 1000)
    return width if family in {"Arial", "Times New Roman"} else round(width * 1.2)


def text_width(text: str, family: str) -> int:
    return sum(advance(family, char) for char in unicodedata.normalize("NFC", text))


def width_limit(theme: Theme) -> float:
    # Thousandths of an em, with a small reserve for renderer rounding.
    return 960 * (1 - 2 * theme.margin) * 1000 / theme.font_size * 0.96


def fit_auxiliary_slide(lines: list[str], theme: Theme) -> Theme:
    """Reduce long credits, titles or musical notes independently of lyric size."""
    space = advance(theme.font, " ")
    widths = [[text_width(word, theme.font) for word in line.split()] for line in lines]
    for size in range(theme.font_size, 11, -1):
        candidate = theme.model_copy(update={"font_size": size})
        limit = width_limit(candidate)
        rows = len(lines)
        widest = 0
        for words in widths:
            used = 0
            for word in words:
                widest = max(widest, word)
                if used and used + space + word > limit:
                    rows += 1
                    used = 0
                used += (space if used else 0) + word
        if widest <= limit and rows * size * 1.35 <= 540 * (1 - 2 * theme.margin):
            return candidate
    return theme.model_copy(update={"font_size": 12})
