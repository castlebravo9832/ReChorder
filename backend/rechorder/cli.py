import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Annotated

import typer

from rechorder.config import data_directory
from rechorder.core.models import GenerationConfig, Song
from rechorder.exporters.chordpro import export_chordpro
from rechorder.services import Application

app = typer.Typer(
    help="ReChorder: local lyric preparation. Prepare songs and export slides.",
    no_args_is_help=True,
)
songs_app = typer.Typer(help="Inspect saved songs.")
app.add_typer(songs_app, name="songs")


def service() -> Application:
    return Application(data_directory())


def output(value: object) -> None:
    typer.echo(json.dumps(value, indent=2, ensure_ascii=False, default=str))


@app.command("import")
def import_files(
    paths: list[Path],
    save: bool = False,
    lyrics_column: str = "lyrics",
    section_column: str = "section",
    title_column: str = "title",
    process_new: bool = False,
) -> None:
    """Preview one or more files. Add --save to commit reviewed imports."""
    application = service()
    failed = False
    for path in paths:
        try:
            preview = application.preview(
                path.read_bytes(),
                path.name,
                {"lyrics": lyrics_column, "section": section_column, "title": title_column},
                process_new=process_new,
            )
            if save and preview.get("decision") == "match":
                raise ValueError(
                    "A saved conversion may match. Review it, or use --process-new to extract this document"
                )
            output(
                application.save_import(Song.model_validate(preview["song"])) if save else preview
            )
        except (ValueError, OSError) as error:
            output({"file": str(path), "error": str(error)})
            failed = True
    if failed:
        raise typer.Exit(1)


@songs_app.command("list")
def songs_list(search: str = "") -> None:
    output(service().repository.list_songs(search))


@songs_app.command("show")
def songs_show(song_id: str) -> None:
    output(service().repository.get_song(song_id).model_dump(mode="json"))


@songs_app.command("chordpro")
def songs_chordpro(song_id: str, revision: str | None = None) -> None:
    """Write the saved chart arrangement to standard output."""
    typer.echo(export_chordpro(service().repository.get_song(song_id, revision)), nl=False)


@songs_app.command("edit")
def songs_edit(song_id: str, file: Path) -> None:
    """Save a reviewed Song JSON as a new revision, preserving original source."""
    song = Song.model_validate_json(file.read_text("utf-8"))
    output(service().edit(song_id, song, str(song.revision_id)).model_dump(mode="json"))


@songs_app.command("revisions")
def songs_revisions(song_id: str) -> None:
    output(service().repository.revisions(song_id))


@app.command("generate")
def generate_command(
    song_id: str,
    arrangement: str | None = None,
    lines: int = 2,
    title_slide: bool = False,
    include_non_lyrical: bool = False,
    include_chords: bool = False,
) -> None:
    order = [s.strip() for s in arrangement.split(",")] if arrangement else None
    output(
        service()
        .generate(
            song_id,
            GenerationConfig(
                lines_per_slide=lines,
                title_slide=title_slide,
                include_non_lyrical=include_non_lyrical,
                include_chords=include_chords,
            ),
            order,
        )
        .model_dump(mode="json")
    )


@songs_app.command("reprocess")
def songs_reprocess(song_id: str) -> None:
    """Print an unsaved processing candidate and diff; use songs edit to commit reviewed JSON."""
    output(service().reprocess(song_id))


@app.command("export")
def export_command(
    presentation_id: str,
    format: Annotated[str, typer.Option("--format")] = "txt",
    delimiter: str = "\n\n",
    output_directory: Path | None = None,
    section_labels: bool = True,
) -> None:
    """Export to the app folder. Optionally copy to a chosen directory."""
    application = service()
    result = application.export(
        presentation_id,
        format,
        delimiter,
        include_section_labels=section_labels,
    )
    if output_directory:
        destination = output_directory.resolve()
        application.check_export_directory(destination)
        destination.mkdir(parents=True, exist_ok=True)
        path = destination / result["filename"]
        with path.open("xb") as stream:
            stream.write(Path(result["path"]).read_bytes())
        result["copied_to"] = str(path)
    output(result)


@app.command("history")
def history_command() -> None:
    output(service().history())


@app.command("backup")
def backup_command(destination: Path) -> None:
    with destination.open("xb") as stream:
        stream.write(service().backup())
    typer.echo(str(destination.resolve()))


@app.command("open-exports")
def open_exports() -> None:
    """Open the staging folder using the OS file manager."""
    directory = service().root / "exports"
    directory.mkdir(parents=True, exist_ok=True)
    if sys.platform == "win32":
        os.startfile(directory)
    elif sys.platform == "darwin":
        subprocess.run(["open", str(directory)], check=True)
    else:
        subprocess.run(["xdg-open", str(directory)], check=True)


@app.command("serve")
def serve(
    port: Annotated[int, typer.Option(min=0, max=65535)] = 8000, open_browser: bool = False
) -> None:
    """Serve only on loopback; no hosting or account required."""
    from rechorder.server import run_server

    run_server(port=port, open_browser=open_browser)


if __name__ == "__main__":
    app()
