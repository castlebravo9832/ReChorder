from io import BytesIO
from itertools import groupby
from uuid import uuid5

from lxml import etree
from pptx import Presentation as PowerPoint
from pptx.dml.color import RGBColor
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt

from rechorder.core.models import Presentation
from rechorder.exporters.base import Capabilities, Exporter, section_name

P14 = "{http://schemas.microsoft.com/office/powerpoint/2010/main}"
SECTION_URI = "{521415D9-36F7-43E2-AB2F-B90AF26B5E84}"


class PptxExporter(Exporter):
    capabilities = Capabilities(
        format="pptx",
        features=[
            "16:9",
            "editable text boxes",
            "fonts",
            "colors",
            "alignment",
            "margins",
            "PowerPoint sections",
        ],
        unsupported_features=[
            "native IDs",
            "beat offsets",
        ],
        editable=True,
        validation="Reopen PPTX and verify slide count and lyric text",
    )

    def export(self, presentation: Presentation, delimiter: str = "\n\n") -> bytes:
        deck = PowerPoint()
        deck.slide_width, deck.slide_height = Pt(960), Pt(540)
        assert deck.slide_width is not None and deck.slide_height is not None
        for source in presentation.slides:
            theme = source.theme
            slide = deck.slides.add_slide(deck.slide_layouts[6])
            if theme.transparent_background:
                slide.background.fill.background()
            else:
                slide.background.fill.solid()
                slide.background.fill.fore_color.rgb = RGBColor.from_string(theme.background[1:])
            margin_x, margin_y = (
                int(deck.slide_width * theme.margin),
                int(deck.slide_height * theme.margin),
            )
            box = slide.shapes.add_textbox(
                margin_x,
                margin_y,
                deck.slide_width - 2 * margin_x,
                deck.slide_height - 2 * margin_y,
            )
            frame = box.text_frame
            frame.word_wrap = True
            frame.vertical_anchor = MSO_ANCHOR.MIDDLE
            frame.margin_left = frame.margin_right = 0
            frame.text = "\n".join(source.lines)
            for paragraph in frame.paragraphs:
                paragraph.alignment = {
                    "left": PP_ALIGN.LEFT,
                    "center": PP_ALIGN.CENTER,
                    "right": PP_ALIGN.RIGHT,
                }[theme.alignment]
                paragraph.font.name = theme.font
                paragraph.font.size = Pt(theme.font_size)
                paragraph.font.color.rgb = RGBColor.from_string(theme.foreground[1:])
            if source.label:
                label = slide.shapes.add_textbox(
                    margin_x, Inches(0.1), deck.slide_width - 2 * margin_x, Inches(0.35)
                )
                label.text = source.label
                label.text_frame.paragraphs[0].font.size = Pt(14)
                label.text_frame.paragraphs[0].font.color.rgb = RGBColor.from_string(
                    theme.foreground[1:]
                )
        # Group each visit independently, including repeats of the same chorus.
        extensions = deck._element.find(qn("p:extLst"))
        if extensions is None:
            extensions = etree.SubElement(deck._element, qn("p:extLst"))
        extension = etree.SubElement(extensions, qn("p:ext"), uri=SECTION_URI)
        section_list = etree.SubElement(extension, P14 + "sectionLst", nsmap={"p14": P14[1:-1]})
        members = zip(presentation.slides, deck.slides, strict=True)
        for (section_id, occurrence), group in groupby(
            members, key=lambda pair: (pair[0].section_id, pair[0].occurrence)
        ):
            slides = list(group)
            name = section_name(slides[0][0])
            section_guid = uuid5(presentation.id, f"{section_id}:{occurrence}")
            section = etree.SubElement(
                section_list, P14 + "section", name=name, id=f"{{{str(section_guid).upper()}}}"
            )
            slide_ids = etree.SubElement(section, P14 + "sldIdLst")
            for _, exported in slides:
                etree.SubElement(slide_ids, P14 + "sldId", id=str(exported.slide_id))
        buffer = BytesIO()
        deck.save(buffer)
        payload = buffer.getvalue()
        verified = PowerPoint(BytesIO(payload))
        if len(verified.slides) != len(presentation.slides):
            raise ValueError("PowerPoint slide-count validation failed")
        for original, actual in zip(presentation.slides, verified.slides, strict=True):
            if actual.shapes[0].text != "\n".join(original.lines):
                raise ValueError("PowerPoint lyric validation failed")
        return payload
