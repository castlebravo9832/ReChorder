import os
from pathlib import Path
from uuid import UUID

from pydantic import AliasChoices, ConfigDict, Field, field_validator, model_validator

from rechorder.core.models import GenerationConfig, Model


class Settings(Model):
    default_format: str = "txt"
    generation: GenerationConfig = Field(default_factory=GenerationConfig)

    @field_validator("default_format")
    @classmethod
    def known_format(cls, value: str) -> str:
        if value not in {"txt", "pptx", "pdf", "pro"}:
            raise ValueError("Default format must be txt, pptx, pdf or pro")
        return value


def data_directory() -> Path:
    override = os.getenv("RECHORDER_DATA_DIR") or os.getenv("PROLYRICS_DATA_DIR")
    if override:
        return Path(override).expanduser().resolve()
    current = Path.home() / ".rechorder"
    previous = Path.home() / ".prolyrics"
    # Keep existing SQLite WAL files, settings and absolute export paths together.
    if not current.exists() and previous.is_dir():
        return previous.resolve()
    return current.resolve()


def database_file(root: Path) -> Path:
    current = root / "rechorder.sqlite3"
    previous = root / "prolyrics.sqlite3"
    return previous if previous.is_file() and not current.exists() else current


class LibraryLayout(Model):
    # Folder moves are independent of song content and immutable revisions.
    version: int = Field(default=0, ge=0)
    folders: list[str] = Field(default_factory=lambda: ["Archive"], max_length=500)
    assignments: dict[UUID, str] = Field(default_factory=dict)
    hide_reimport_tip: bool = False

    @model_validator(mode="after")
    def valid_layout(self) -> "LibraryLayout":
        seen = {"unfiled"}
        for name in self.folders:
            if (
                not name.strip()
                or name != name.strip()
                or len(name) > 80
                or name.casefold() in seen
            ):
                raise ValueError("Choose distinct folder names between 1 and 80 characters")
            seen.add(name.casefold())
        if not set(self.assignments.values()).issubset(self.folders):
            raise ValueError("Each song must belong to a listed folder or be unfiled")
        return self


class StoredSettings(Settings):
    library_layout: LibraryLayout = Field(default_factory=LibraryLayout)
    # Ignore obsolete keys in files on disk. API requests still use strict Settings.
    model_config = ConfigDict(extra="ignore")
    protected_export_directories: list[str] = Field(
        default_factory=list,
        validation_alias=AliasChoices("protected_export_directories", "library_paths"),
    )


def stored_settings(root: Path) -> StoredSettings:
    path = root / "settings.json"
    if not path.exists():
        return StoredSettings()
    return StoredSettings.model_validate_json(path.read_bytes())


def load_settings(root: Path) -> Settings:
    return Settings.model_validate(
        stored_settings(root).model_dump(include=set(Settings.model_fields))
    )


def save_settings(root: Path, settings: Settings) -> None:
    stored = stored_settings(root)
    stored.default_format = settings.default_format
    stored.generation = settings.generation
    write_settings(root, stored)


def write_settings(root: Path, stored: StoredSettings) -> None:
    root.mkdir(parents=True, exist_ok=True)
    temp = root / "settings.json.tmp"
    temp.write_text(stored.model_dump_json(indent=2), encoding="utf-8")
    temp.replace(root / "settings.json")
