"""Experimental standalone ProPresenter documents. Never open a live library."""

import re
import struct
from functools import cache
from itertools import groupby
from pathlib import Path
from typing import Any
from uuid import uuid4

from google.protobuf import descriptor_pb2, descriptor_pool, message_factory

from rechorder.core.models import Presentation, Slide, Theme
from rechorder.exporters.base import Capabilities, Exporter, section_name

# Match the preview's coordinate system. Doubling only the slide dimensions
# would halve the visible size of a 72-point line.
WIDTH, HEIGHT = 960, 540
POSTSCRIPT_NAMES = {
    "Arial": "ArialMT",
    "Arial Black": "Arial-Black",
    "Arial Narrow": "ArialNarrow",
    "Courier New": "CourierNewPSMT",
    "Times New Roman": "TimesNewRomanPSMT",
    "Trebuchet MS": "TrebuchetMS",
}
GROUP_COLORS = {
    "verse": "#16689F",
    "chorus": "#B41452",
    "bridge": "#783BA3",
    "tag": "#B3342C",
    "prechorus": "#9B4A26",
}


@cache
def presentation_type() -> Any:
    """Load the MIT-licensed Pro7 descriptors in an isolated namespace."""
    path = Path(__file__).with_name("schemas") / "presentation-7.16.2.pb"
    pool = descriptor_pool.DescriptorPool()
    for file in descriptor_pb2.FileDescriptorSet.FromString(path.read_bytes()).file:
        pool.Add(file)
    return message_factory.GetMessageClass(pool.FindMessageTypeByName("rv.data.Presentation"))


def _id() -> str:
    return str(uuid4()).upper()


def _color(target: Any, hex_color: str) -> None:
    target.red, target.green, target.blue = (c / 255 for c in bytes.fromhex(hex_color[1:]))
    target.alpha = 1


def _escape(value: str) -> str:
    result = []
    for char in value:
        if char in "\\{}":
            result.append("\\" + char)
        elif char == "\n":
            result.append("\\par\n")
        elif char == "\t":
            result.append("\\tab ")
        elif " " <= char <= "~":
            result.append(char)
        else:
            # RTF uses signed UTF-16 units, including pairs for supplementary characters.
            for (unit,) in struct.iter_unpack("<h", char.encode("utf-16-le")):
                result.append(f"\\u{unit}?")
    return "".join(result)


def _rtf(value: str, theme: Theme, font_name: str, size: int, alignment: str) -> bytes:
    if not re.fullmatch(r"[A-Za-z0-9 ._-]+", font_name):
        raise ValueError("Select a supported font before exporting to ProPresenter.")
    red, green, blue = bytes.fromhex(theme.foreground[1:])
    align = {"left": "ql", "center": "qc", "right": "qr"}[alignment]
    return (
        r"{\rtf1\ansi\ansicpg1252\cocoartf2709\cocoatextscaling0\cocoaplatform0"
        r"{\fonttbl\f0\fnil\fcharset0 "
        + font_name
        + ";}"
        + rf"{{\colortbl;\red{red}\green{green}\blue{blue};}}"
        + rf"\uc1\pard\{align}\f0\fs{size * 2}\cf1\CocoaLigature0 "
        + _escape(value)
        + "}"
    ).encode("ascii")


def _add_text(base: Any, source: Slide, *, label: bool = False) -> None:
    theme = source.theme
    text = source.label if label else "\n".join(source.lines)
    size = 14 if label else theme.font_size
    alignment = "left" if label else theme.alignment
    box = base.elements.add(info=2).element  # Text element, independent of installed themes.
    box.uuid.string = _id()
    box.name = "Section" if label else source.kind.title()
    box.opacity = 1
    box.bounds.origin.x = WIDTH * theme.margin
    box.bounds.origin.y = 7.2 if label else HEIGHT * theme.margin
    box.bounds.size.width = WIDTH * (1 - 2 * theme.margin)
    box.bounds.size.height = 25.2 if label else HEIGHT * (1 - 2 * theme.margin)
    box.path.closed = True
    box.path.shape.type = "TYPE_RECTANGLE"
    for x, y in ((0, 0), (1, 0), (1, 1), (0, 1)):
        corner = box.path.points.add()
        for point in (corner.point, corner.q0, corner.q1):
            point.x, point.y = x, y

    style = box.text.attributes
    style.font.name = POSTSCRIPT_NAMES.get(theme.font, theme.font)
    style.font.family = theme.font
    style.font.face = "Regular"
    style.font.size = size
    _color(style.text_solid_fill, theme.foreground)
    style.paragraph_style.alignment = "ALIGNMENT_" + alignment.upper()
    style.paragraph_style.line_height_multiple = 1
    box.text.vertical_alignment = "VERTICAL_ALIGNMENT_MIDDLE"
    box.text.scale_behavior = "SCALE_BEHAVIOR_NONE"
    box.text.margins.SetInParent()
    box.text.rtf_data = _rtf(text, theme, style.font.name, size, alignment)


class ProPresenterExporter(Exporter):
    capabilities = Capabilities(
        format="pro",
        features=[
            "experimental native file",
            "editable RTF",
            "fixed text boxes",
            "section groups",
            "clear or solid backgrounds",
        ],
        unsupported_features=[
            "live library delivery",
            "media",
            "version-specific import guarantees",
        ],
        editable=True,
        validation="Protobuf round-trip and cue order. Application rendering unverified.",
    )

    def export(self, presentation: Presentation, delimiter: str = "\n\n") -> bytes:
        document = presentation_type()()
        document.uuid.string = _id()
        document.name = presentation.title
        document.application_info.application = "APPLICATION_PROPRESENTER"
        document.application_info.application_version.major_version = 7
        arrangement = document.arrangements.add(name="ReChorder")
        arrangement.uuid.string = _id()
        document.selected_arrangement.CopyFrom(arrangement.uuid)
        # A repeated visit can have a different ending. Keep each group independent.
        for _, visit in groupby(presentation.slides, lambda s: (s.section_id, s.occurrence)):
            group = document.cue_groups.add()
            group.group.uuid.string = _id()
            arrangement.group_identifiers.add().CopyFrom(group.group.uuid)
            for index, source in enumerate(visit):
                if not index:
                    group.group.name = section_name(source)
                    role = re.sub(r"[\d_-]+$", "", source.section_id)
                    _color(group.group.color, GROUP_COLORS.get(role, "#506559"))
                cue = document.cues.add(isEnabled=True)
                cue.uuid.string = _id()
                group.cue_identifiers.add().CopyFrom(cue.uuid)
                action = cue.actions.add(isEnabled=True, type="ACTION_TYPE_PRESENTATION_SLIDE")
                action.uuid.string = _id()
                base = action.slide.presentation.base_slide
                base.uuid.string = _id()
                base.size.width, base.size.height = WIDTH, HEIGHT
                if not source.theme.transparent_background:
                    base.draws_background_color = True
                    _color(base.background_color, source.theme.background)
                _add_text(base, source)
                if source.label:
                    _add_text(base, source, label=True)
        payload = document.SerializeToString()
        check = presentation_type().FromString(payload)
        ordered_ids = [ref.string for group in check.cue_groups for ref in group.cue_identifiers]
        if (
            check != document
            or len(check.cues) != len(presentation.slides)
            or ordered_ids != [cue.uuid.string for cue in check.cues]
        ):
            raise ValueError("Native presentation validation failed")
        return payload
