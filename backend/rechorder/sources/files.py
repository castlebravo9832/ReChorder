import csv
import hashlib
import io
import re
import zipfile
from abc import ABC, abstractmethod
from collections import Counter
from copy import copy
from pathlib import Path
from urllib.parse import unquote

import pdfplumber
from charset_normalizer import from_bytes
from docx import Document
from docx.table import Table
from docx.text.paragraph import Paragraph
from pdfminer.pdfdocument import PDFPasswordIncorrect
from pdfplumber.page import Page
from pdfplumber.utils.exceptions import PdfminerException
from striprtf.striprtf import rtf_to_text

from rechorder.core.chordpro import EXTENSIONS as CHORDPRO_EXTENSIONS
from rechorder.core.documents import SourceDocument, SourceLine, TextSpan
from rechorder.core.models import Model, Provenance
from rechorder.sources.pdf_ligatures import LigatureResources, decoded_ligatures, glyph_position

MAX_BYTES = 20 * 1024 * 1024


class ImportFailure(ValueError):
    pass


class Extraction(Model):
    filename: str
    text: str
    provenance: list[Provenance]
    warnings: list[str] = []
    source_hash: str
    original_filename: str = ""
    document: SourceDocument


def decode(data: bytes) -> str:
    return decode_info(data)[0]


def decode_info(data: bytes) -> tuple[str, str, bool]:
    for encoding in (
        "utf-8-sig",
        "utf-16" if data.startswith((b"\xff\xfe", b"\xfe\xff")) else "utf-8",
    ):
        try:
            return data.decode(encoding), encoding, False
        except UnicodeError:
            pass
    detected = from_bytes(data).best()
    if detected is None:
        raise ImportFailure("Could not detect text encoding; save the file as UTF-8")
    return str(detected), detected.encoding, True


def document_from_parts(parts: list[Provenance], name: str, kind: str) -> SourceDocument:
    lines: list[SourceLine] = []
    for part in parts:
        for text in part.text.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
            lines.append(
                SourceLine(
                    id=f"line-{len(lines) + 1:06d}",
                    text=text,
                    page=part.page,
                    paragraph=part.paragraph,
                )
            )
    return SourceDocument(filename=name, source_type=kind, lines=lines)


class FileAdapter(ABC):
    extensions: tuple[str, ...]

    @abstractmethod
    def extract(
        self, data: bytes, name: str, mapping: dict[str, str]
    ) -> tuple[list[Provenance], list[str]]:
        """Extract ordered, attributed text without saving a song."""

    def read(
        self, data: bytes, name: str, mapping: dict[str, str]
    ) -> tuple[list[Provenance], list[str], SourceDocument]:
        parts, warnings = self.extract(data, name, mapping)
        return parts, warnings, document_from_parts(parts, name, self.extensions[0][1:])


def paragraphs(text: str, name: str, kind: str) -> list[Provenance]:
    return [
        Provenance(source_type=kind, source=name, paragraph=i + 1, text=p)
        for i, p in enumerate(text.replace("\r\n", "\n").replace("\r", "\n").split("\n"))
    ]


class TextAdapter(FileAdapter):
    extensions: tuple[str, ...] = (".txt",)

    def extract(
        self, data: bytes, name: str, mapping: dict[str, str]
    ) -> tuple[list[Provenance], list[str]]:
        text = decode(data)
        if "\x00" in text:
            raise ImportFailure("Binary data is not a lyric text file")
        return paragraphs(text, name, self.extensions[0][1:]), []


class ChordProAdapter(TextAdapter):
    extensions = CHORDPRO_EXTENSIONS


class CsvAdapter(FileAdapter):
    extensions = (".csv",)

    def extract(
        self, data: bytes, name: str, mapping: dict[str, str]
    ) -> tuple[list[Provenance], list[str]]:
        text = decode(data)
        try:
            dialect = csv.Sniffer().sniff(text[:8192], delimiters=",;\t")
        except csv.Error:
            dialect = csv.excel
        reader = csv.DictReader(io.StringIO(text), dialect=dialect)
        lyric_column = mapping.get("lyrics", "lyrics")
        section_column = mapping.get("section", "section")
        title_column = mapping.get("title", "title")
        if lyric_column not in (reader.fieldnames or []):
            raise ImportFailure(
                f"CSV needs a lyrics column mapping. Available: {reader.fieldnames}"
            )
        result = []
        last_section = None
        titles: set[str] = set()
        for row_number, row in enumerate(reader, start=2):
            title = row.get(title_column, "")
            if title:
                titles.add(title)
            section = row.get(section_column, "")
            if section and section != last_section:
                result.append(
                    Provenance(source_type="csv", source=name, paragraph=row_number, text=section)
                )
                last_section = section
            lyric = row.get(lyric_column)
            if lyric is None:
                raise ImportFailure(f"Malformed CSV row {row_number}")
            result.append(
                Provenance(source_type="csv", source=name, paragraph=row_number, text=lyric)
            )
        if len(titles) > 1:
            raise ImportFailure("CSV contains multiple songs; split it into one file per song")
        if titles:
            result.insert(
                0, Provenance(source_type="csv", source=name, paragraph=1, text=next(iter(titles)))
            )
        return result, []


class RtfAdapter(FileAdapter):
    extensions = (".rtf",)

    def extract(
        self, data: bytes, name: str, mapping: dict[str, str]
    ) -> tuple[list[Provenance], list[str]]:
        if not data.lstrip().startswith(b"{\\rtf"):
            raise ImportFailure("Not a valid RTF document")
        return paragraphs(rtf_to_text(data.decode("latin-1"), errors="replace"), name, "rtf"), []


class DocxAdapter(FileAdapter):
    extensions = (".docx",)

    def extract(
        self, data: bytes, name: str, mapping: dict[str, str]
    ) -> tuple[list[Provenance], list[str]]:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            if sum(info.file_size for info in archive.infolist()) > 100 * 1024 * 1024:
                raise ImportFailure("DOCX expanded contents exceed 100 MB")
        document = Document(io.BytesIO(data))
        result: list[Provenance] = []
        for element in document.element.body.iterchildren():
            if element.tag.endswith("}p"):
                parts = [Paragraph(element, document)]
            elif element.tag.endswith("}tbl"):
                table = Table(element, document)
                # Word exposes a merged cell at each covered grid position.
                seen = set()
                parts = []
                for row in table.rows:
                    for cell in row.cells:
                        if cell._tc not in seen:
                            parts.extend(cell.paragraphs)
                            seen.add(cell._tc)
            else:
                continue
            for paragraph in parts:
                result.append(
                    Provenance(
                        source_type="docx",
                        source=name,
                        paragraph=len(result) + 1,
                        text=paragraph.text,
                    )
                )
        return result, []


def pdf_runs(
    page: Page, page_number: int, offset: int, resources: LigatureResources
) -> list[SourceLine]:
    """Keep consecutive glyphs from one paint run together for layout reconstruction."""
    rows: list[SourceLine] = []
    left, top, right, bottom = page.cropbox
    width, height = right - left, bottom - top
    chars: list[dict] = []
    recovered = decoded_ligatures(page, resources)

    def flush() -> None:
        if not chars:
            return
        first = chars[0]
        bbox = (
            min(c["x0"] for c in chars) - left,
            min(c["top"] for c in chars) - top,
            max(c["x1"] for c in chars) - left,
            max(c["bottom"] for c in chars) - top,
        )
        parts = []
        repairs = {}
        column = 0
        for char in chars:
            decoded = char["text"]
            if decoded == "\0" and recovered:
                if ligature := recovered.get(glyph_position(char)):
                    repairs[column] = ligature
            parts.append(decoded)
            column += len(decoded)
        text = "".join(parts)
        span = TextSpan(
            text=text,
            bbox=bbox,
            font=first["fontname"],
            size=first["size"],
            baseline=page.height - first["matrix"][5] + page.mediabox[1] - top,
            recovered_glyphs=repairs,
        )
        rows.append(
            SourceLine(
                id=f"line-{offset + len(rows) + 1:06d}",
                page=page_number,
                paragraph=len(rows) + 1,
                text=text,
                bbox=bbox,
                spans=[span],
                page_width=width,
                page_height=height,
            )
        )
        chars.clear()

    previous_key = None
    for char in page.chars:
        if (
            char["x1"] <= left
            or char["x0"] >= right
            or char["bottom"] <= top
            or char["top"] >= bottom
        ):
            flush()
            continue
        key = (
            char["fontname"],
            round(char["size"], 1),
            round(char["matrix"][5], 1),
            char["upright"],
        )
        if chars and (
            key != previous_key or abs(char["x0"] - chars[-1]["x1"]) > 0.15 * char["size"]
        ):
            flush()
        chars.append(char)
        previous_key = key
    flush()
    return rows


class PdfAdapter(FileAdapter):
    extensions = (".pdf",)

    def extract(
        self, data: bytes, name: str, mapping: dict[str, str]
    ) -> tuple[list[Provenance], list[str]]:
        parts, warnings, _document = self.read(data, name, mapping)
        return parts, warnings

    def read(
        self, data: bytes, name: str, mapping: dict[str, str]
    ) -> tuple[list[Provenance], list[str], SourceDocument]:
        evidence = SourceDocument(filename=name, source_type="pdf")
        warnings = evidence.warnings
        edge_counts: Counter[str] = Counter()
        candidates: dict[int, list[SourceLine]] = {}

        def signature(text: str) -> str:
            return re.sub(r"\s*[-–—]\s*\d+\s*$", "", " ".join(text.casefold().split()))

        try:
            pdf = pdfplumber.open(io.BytesIO(data))
        except PdfminerException as error:
            if isinstance(error.__context__, PDFPasswordIncorrect):
                raise ImportFailure("PDF is encrypted; provide an unlocked copy") from error
            raise
        with pdf as document:
            if len(document.pages) > 500:
                raise ImportFailure("PDF exceeds 500 pages")
            resources = LigatureResources()
            for number, page in enumerate(document.pages, start=1):
                if page.rotation:
                    # Keep evidence in unrotated page coordinates, as in saved revisions.
                    obj = copy(page.page_obj)
                    obj.attrs = {**obj.attrs, "Rotate": 0}
                    obj.rotate = 0
                    page = Page(document, obj, number)
                page_lines = pdf_runs(page, number, len(evidence.lines), resources)
                if not any(line.text.strip() for line in page_lines):
                    warnings.append(
                        f"Page {number} has no selectable text; OCR is required for that page"
                    )
                elif (
                    sum(len(line.text.strip()) for line in page_lines) < 250
                    and len(page.curves) + len(page.rects) + len(page.lines) > 100
                ):
                    warnings.append(
                        f"Page {number} has little selectable text and many vector shapes; "
                        "the lyric body may require OCR. Review source coverage."
                    )
                candidates[number] = [
                    line
                    for i, line in enumerate(page_lines)
                    if line.bbox
                    and (
                        line.bbox[1] < (page.cropbox[3] - page.cropbox[1]) * 0.12
                        or line.bbox[3] > (page.cropbox[3] - page.cropbox[1]) * 0.88
                        or (len(page_lines) > 3 and i in {0, len(page_lines) - 1})
                    )
                ]
                page.close()
                edge_counts.update({signature(line.text) for line in candidates[number]})
                evidence.lines.extend(page_lines)
                evidence.lines.append(
                    SourceLine(id=f"line-{len(evidence.lines) + 1:06d}", text="", page=number)
                )
            repeated = {
                key
                for key, count in edge_counts.items()
                if count >= 2 and count >= len(document.pages) * 0.6
            }
            for page_candidates in candidates.values():
                for line in page_candidates:
                    protected = re.search(
                        r"ccli|copyright|©|\b(?:verse|chorus|bridge|turnaround|intro|outro)\b",
                        line.text,
                        re.I,
                    )
                    line.repeated_edge = signature(line.text) in repeated and not protected
            if any(line.repeated_edge for line in evidence.lines):
                warnings.append(
                    "Repeated page-edge text was omitted from the preview; original PDF is preserved"
                )
        if not any(line.text.strip() for line in evidence.lines):
            raise ImportFailure("PDF has no selectable text. OCR is necessary before importing")
        parts = [
            Provenance(
                source_type="pdf",
                source=name,
                page=line.page,
                paragraph=line.paragraph,
                text=line.text,
            )
            for line in evidence.lines
            if not line.repeated_edge
        ]
        return parts, warnings, evidence


ADAPTERS: list[FileAdapter] = [
    TextAdapter(),
    ChordProAdapter(),
    CsvAdapter(),
    RtfAdapter(),
    DocxAdapter(),
    PdfAdapter(),
]


def extract_file(data: bytes, filename: str, mapping: dict[str, str] | None = None) -> Extraction:
    name = filename.replace("\\", "/").rsplit("/", 1)[-1]
    original_filename = name
    name = unquote(name).replace("\\", "/").rsplit("/", 1)[-1]
    name = re.sub(r"[^\w. ()-]", "_", name)[:200]
    if not data or len(data) > MAX_BYTES:
        raise ImportFailure("File must be nonempty and at most 20 MB")
    adapter = next((a for a in ADAPTERS if Path(name).suffix.lower() in a.extensions), None)
    if Path(name).suffix.lower() == ".pro" and data.startswith(b"\x0a") and b"\x00" in data[:4096]:
        raise ImportFailure(
            "Native ProPresenter .pro is export-only. Import a text ChordPro chart instead."
        )
    if Path(name).suffix.lower() == ".pages":
        raise ImportFailure(
            "In Apple Pages, choose File > Export To > Word, then import the .docx copy."
        )
    if adapter is None:
        raise ImportFailure(
            "Unsupported file. Use ChordPro, TXT, CSV, RTF, DOCX, or text-based PDF"
        )
    try:
        parts, warnings, document = adapter.read(data, name, mapping or {})
    except ImportFailure:
        raise
    except Exception as error:
        raise ImportFailure(f"Cannot read {name}: document is malformed or unsupported") from error
    text = "\n".join(p.text for p in parts)
    if Path(name).suffix.lower() in {".txt", ".csv", *CHORDPRO_EXTENSIONS}:
        _text, document.encoding, document.encoding_uncertain = decode_info(data)
        if document.encoding_uncertain:
            warnings.append(
                f"Detected {document.encoding}; confirm accented characters in the preview"
            )
    document.warnings = list(warnings)
    if not text.strip():
        raise ImportFailure("Document contains no lyric text")
    if len(text) > 2_000_000:
        raise ImportFailure("Extracted text exceeds 2 million characters")
    return Extraction(
        filename=name,
        text=text,
        provenance=parts,
        warnings=warnings,
        source_hash=hashlib.sha256(data).hexdigest(),
        original_filename=original_filename,
        document=document,
    )
