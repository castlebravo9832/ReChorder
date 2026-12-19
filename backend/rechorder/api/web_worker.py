"""Single-use web conversion worker. Input and output travel only over pipes."""

import json
import sys
from pathlib import Path
from typing import Literal
from urllib.parse import unquote

from pydantic import Field, ValidationError

from rechorder.core.documents import BlockOverride, ProcessingOptions
from rechorder.core.generation import generate
from rechorder.core.models import GenerationConfig, Model, Presentation, Song


class Review(Model):
    song: Song
    options: ProcessingOptions
    overrides: dict[str, BlockOverride]


class Preview(Model):
    song: Song
    config: GenerationConfig
    arrangement: list[str] = Field(max_length=200)

    def slides(self) -> Presentation:
        # Bound repetition before layout, including repeated non-lyrical passages.
        sizes = {s.id: 1 + len(s.lines) + len(s.musical_blocks) for s in self.song.sections}
        if sum(sizes.get(i, 0) for i in self.arrangement) > 3000:
            raise ValueError("Arrangement too long")
        return generate(self.song, self.config, self.arrangement)


class Export(Preview):
    format: Literal["txt", "pptx", "pdf", "pro"]
    delimiter: str = Field(default="\n\n", min_length=1, max_length=100)
    include_section_labels: bool = True


def convert(action: str, data: bytes, filename: str) -> tuple[str, bytes]:
    if action == "extract":
        from rechorder.conversion import Converter
        from rechorder.sources.files import extract_file

        name = unquote(filename)
        if Path(name).suffix.lower() not in {
            ".txt",
            ".rtf",
            ".docx",
            ".pdf",
            ".cho",
            ".chopro",
            ".crd",
            ".chordpro",
            ".pro",
        }:
            raise ValueError("File type")
        extraction = extract_file(data, name)
        song = Converter().file_song(extraction)
        song.source_blob_hash = None
        song.provenance = []
        return "json", song.model_dump_json().encode()

    if action == "review":
        from rechorder.conversion import Converter

        review = Review.model_validate_json(data)
        result = Converter().review_candidate(review.song, review.options, review.overrides)
        return "json", json.dumps(result, ensure_ascii=False).encode()

    if action == "preview":
        preview = Preview.model_validate_json(data)
        return "json", preview.slides().model_dump_json().encode()

    if action == "export":
        from rechorder.conversion import Converter

        draft = Export.model_validate_json(data)
        payload = Converter().render(
            draft.slides(), draft.format, draft.delimiter, draft.include_section_labels, draft.song
        )
        return draft.format, payload
    raise ValueError("Unknown operation")


def main() -> int:
    if sys.platform.startswith("linux"):
        import resource

        # Linux only. The parent enforces a separate wall clock deadline.
        resource.setrlimit(resource.RLIMIT_AS, (768 * 1024**2, 768 * 1024**2))
        resource.setrlimit(resource.RLIMIT_CPU, (10, 10))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    try:
        filename = sys.stdin.buffer.readline(2049).decode("ascii").strip()
        kind, payload = convert(sys.argv[1], sys.stdin.buffer.read(), filename)
        if len(payload) > (8 if kind == "json" else 32) * 1024**2:
            return 4
        sys.stdout.buffer.write(kind.encode() + b"\n" + payload)
        return 0
    except ValidationError:
        return 2
    except ValueError as exc:
        if str(exc).startswith("A single word exceeds"):
            return 5
        if str(exc).startswith("No slides to generate"):
            return 6
        return 3
    except MemoryError:
        return 4


if __name__ == "__main__":
    sys.exit(main())
