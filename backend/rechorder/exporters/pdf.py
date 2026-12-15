"""Fixed-layout slides for PDF viewers and image-based presentation import."""

from functools import lru_cache
from io import BytesIO

import pdfplumber
from reportlab.lib.colors import HexColor
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFError, TTFont
from reportlab.pdfgen.canvas import Canvas

from rechorder.core.models import Presentation, Slide, Theme
from rechorder.core.slide_fonts import installed_font
from rechorder.exporters.base import Capabilities, Exporter, section_name

WIDTH, HEIGHT = 960, 540


@lru_cache(maxsize=32)
def _pdf_font(family: str) -> str:
    font = installed_font(family)
    if font is not None:
        name = "ReChorder-" + family.replace(" ", "")
        try:
            pdfmetrics.registerFont(TTFont(name, str(font.path)))
        except (OSError, TTFError) as error:
            raise ValueError(f"Cannot embed {family} in a PDF. Choose another font.") from error
        return name
    # Match the generic measurements used for missing fonts in the preview.
    return {"Courier New": "Courier", "Times New Roman": "Times-Roman"}.get(family, "Helvetica")


def _background(theme: Theme) -> str:
    if not theme.transparent_background:
        return theme.background

    # A JPEG-based importer cannot preserve alpha. Use whichever of black
    # and white gives the stronger contrast against the saved foreground.
    def linear(value: int) -> float:
        c = value / 255
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    r, g, b = map(linear, bytes.fromhex(theme.foreground[1:]))
    return "#000000" if 0.2126 * r + 0.7152 * g + 0.0722 * b > 0.179 else "#FFFFFF"


def _fit(slide: Slide, font: str) -> tuple[int, list[str]]:
    # Never repaginate a saved deck. Titles, credits and older arrangements
    # can have lines that were only soft-wrapped by the browser.
    width = WIDTH * (1 - 2 * slide.theme.margin)
    height = HEIGHT * (1 - 2 * slide.theme.margin)
    for size in range(slide.theme.font_size, 11, -1):
        rows: list[str] = []
        for line in slide.lines:
            if pdfmetrics.stringWidth(line, font, size) <= width:
                rows.append(line)
                continue
            row = ""
            for word in line.split():
                candidate = f"{row} {word}" if row else word
                if row and pdfmetrics.stringWidth(candidate, font, size) > width:
                    rows.append(row)
                    row = word
                else:
                    row = candidate
            rows.append(row)
        if len(rows) * 1.35 * size <= height and all(
            pdfmetrics.stringWidth(row, font, size) <= width for row in rows
        ):
            return size, rows
    raise ValueError(f"Text in {section_name(slide)} cannot fit on one PDF page. Review the slide.")


def _draw_page(canvas: Canvas, slide: Slide) -> None:
    theme = slide.theme
    font = _pdf_font(theme.font)
    size, rows = _fit(slide, font)
    canvas.setFillColor(HexColor(_background(theme)))
    canvas.rect(0, 0, WIDTH, HEIGHT, fill=1, stroke=0)
    canvas.setFillColor(HexColor(theme.foreground))
    margin = WIDTH * theme.margin
    if slide.label:
        label_size = min(
            14, (WIDTH - 2 * margin) / max(pdfmetrics.stringWidth(slide.label, font, 1), 1)
        )
        canvas.setFont(font, label_size)
        canvas.drawString(margin, HEIGHT - 22, slide.label)
    canvas.setFont(font, size)
    leading = size * 1.35
    ascent, descent = pdfmetrics.getAscentDescent(font, size)
    baseline = (HEIGHT + (len(rows) - 1) * leading - ascent + abs(descent)) / 2
    for row in rows:
        if theme.alignment == "left":
            canvas.drawString(margin, baseline, row)
        elif theme.alignment == "right":
            canvas.drawRightString(WIDTH - margin, baseline, row)
        else:
            canvas.drawCentredString(WIDTH / 2, baseline, row)
        baseline -= leading
    canvas.showPage()


def _validate(payload: bytes, presentation: Presentation) -> None:
    with pdfplumber.open(BytesIO(payload)) as doc:
        if len(doc.pages) != len(presentation.slides):
            raise ValueError("PDF page count does not match the saved arrangement")
        for page, slide in zip(doc.pages, presentation.slides, strict=True):
            if (page.width, page.height) != (WIDTH, HEIGHT):
                raise ValueError("PDF slide dimensions are incorrect")
            expected = "".join([slide.label, *slide.lines])
            actual = "".join(char["text"] for char in page.chars)
            if "".join(actual.split()) != "".join(expected.split()):
                raise ValueError(
                    f"PDF text on page {page.page_number} could not be verified. Try another font."
                )
            page.close()


class PdfExporter(Exporter):
    capabilities = Capabilities(
        format="pdf",
        features=["16:9", "searchable text", "one page per slide", "section bookmarks"],
        unsupported_features=["transparent backgrounds", "editable slide objects"],
        editable=False,
        validation="Reopen PDF and verify page count, dimensions and text in order",
    )

    def export(self, presentation: Presentation, delimiter: str = "\n\n") -> bytes:
        output = BytesIO()
        canvas = Canvas(output, pagesize=(WIDTH, HEIGHT), pageCompression=1)
        canvas.setTitle(presentation.title)
        canvas.setCreator("ReChorder")
        previous = None
        for index, slide in enumerate(presentation.slides):
            visit = (slide.section_id, slide.occurrence)
            if previous != visit:
                key = f"slide-{index}"
                canvas.bookmarkPage(key)
                canvas.addOutlineEntry(section_name(slide), key)
                previous = visit
            _draw_page(canvas, slide)
        canvas.save()
        payload = output.getvalue()
        _validate(payload, presentation)
        return payload
