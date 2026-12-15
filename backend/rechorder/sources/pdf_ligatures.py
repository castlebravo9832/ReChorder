"""Recover verified Type 3 glyphs with broken Unicode maps in SongSelect PDFs."""

from collections import defaultdict
from collections.abc import Iterator, Mapping
from hashlib import sha256
from typing import Any

from pdfminer.converter import PDFPageAggregator
from pdfminer.layout import LTChar, LTContainer, LTItem
from pdfminer.pdffont import PDFFont, PDFType3Font
from pdfminer.pdfinterp import PDFPageInterpreter, PDFResourceManager
from pdfminer.pdftypes import PDFStream, resolve1
from pdfminer.psparser import PSLiteral
from pdfplumber.page import Page

# SHA-256 of decoded Type 3 glyph drawing programs. Each glyph was identified
# visually from a source crop. Some have identical advance widths and different
# outlines, so width and subset glyph number alone cannot identify them.
DRAWINGS = {
    "aaeda6c413509d1e550d5b8c8261ae15a69837163c2ad529c21980610975e5d5": "\ufb02",
    "fe998b6a4da2d81fb40c55669504577c048af3cee64aaaa3eb1e1414a78f1693": "\ufb01",
    "d3d5f6eff31931fa666f6ed44f2f63e15b4de16473b17ba4c63647387046fb14": "\ufb03",
    "2fc0d1e71ff12b0d3d8d7e13d0fa79d742ecdbbb374b4ea014f02692edef685e": "\ufb00",
    "64419947b82fc15ec793170635667303326c38bfcdd384d2b8ff05b7f0de8bfd": "\ufb03",
}
LIGATURES = frozenset(DRAWINGS.values())
GlyphPosition = tuple[str, float, float, float, float]


class LigatureResources(PDFResourceManager):
    """Use a separate resource manager so the unmodified extraction stays available."""

    def get_font(self, objid: object, spec: Mapping[str, object]) -> PDFFont:
        font = super().get_font(objid, spec)
        if not isinstance(font, PDFType3Font) or not font.unicode_map:
            return font
        unicode_map = font.unicode_map.cid2unichr
        if "\0" not in unicode_map.values():
            return font
        encoding = resolve1(spec.get("Encoding"))
        drawings = resolve1(spec.get("CharProcs"))
        if not isinstance(encoding, dict) or not isinstance(drawings, dict):
            return font
        differences = resolve1(encoding.get("Differences"))
        if not isinstance(differences, list):
            return font
        code = 0
        for entry in differences:
            if isinstance(entry, int):
                code = entry
                continue
            if isinstance(entry, PSLiteral) and unicode_map.get(code) == "\0":
                drawing = resolve1(drawings.get(entry.name))
                if isinstance(drawing, PDFStream):
                    digest = sha256(drawing.get_data()).hexdigest()
                    if ligature := DRAWINGS.get(digest):
                        unicode_map[code] = ligature
            code += 1
        return font


def _chars(item: LTItem) -> Iterator[LTChar]:
    if isinstance(item, LTChar):
        yield item
    elif isinstance(item, LTContainer):
        for child in item:
            yield from _chars(child)


def glyph_position(char: Mapping[str, Any]) -> GlyphPosition:
    return char["fontname"], char["x0"], char["top"], char["x1"], char["bottom"]


def decoded_ligatures(page: Page, resources: LigatureResources) -> dict[GlyphPosition, str]:
    """Read the original paint coordinates with a corrected Unicode map for known glyphs."""
    missing = {glyph_position(char) for char in page.chars if char["text"] == "\0"}
    if not missing:
        return {}
    device = PDFPageAggregator(resources, pageno=page.page_number, laparams=page.pdf.laparams)
    try:
        PDFPageInterpreter(resources, device).process_page(page.page_obj)
    except Exception:
        # A failed second pass leaves the original page and its review flags usable.
        return {}
    candidates: dict[GlyphPosition, set[str]] = defaultdict(set)
    for char in _chars(device.get_result()):
        position = glyph_position(page.process_object(char))
        if position in missing:
            candidates[position].add(char.get_text())
    return {
        position: values.pop()
        for position, values in candidates.items()
        if len(values) == 1 and values <= LIGATURES
    }
