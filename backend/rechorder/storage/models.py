from datetime import UTC, datetime

from sqlalchemy import JSON, DateTime, ForeignKey, Integer, LargeBinary, String, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def now() -> datetime:
    return datetime.now(UTC)


class Base(DeclarativeBase):
    pass


class SongRow(Base):
    __tablename__ = "songs"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    title: Mapped[str]
    normalized_title: Mapped[str] = mapped_column(index=True)
    ccli_number: Mapped[str | None] = mapped_column(String, unique=True)
    metadata_json: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=now)


class RevisionRow(Base):
    __tablename__ = "song_revisions"
    __table_args__ = (UniqueConstraint("song_id", "number"),)
    id: Mapped[str] = mapped_column(String, primary_key=True)
    song_id: Mapped[str] = mapped_column(ForeignKey("songs.id"), index=True)
    number: Mapped[int] = mapped_column(Integer)
    content: Mapped[dict] = mapped_column(JSON)
    content_hash: Mapped[str] = mapped_column(index=True)
    source_provenance: Mapped[list] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)


class PresentationRow(Base):
    __tablename__ = "presentations"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    revision_id: Mapped[str] = mapped_column(ForeignKey("song_revisions.id"))
    arrangement: Mapped[list] = mapped_column(JSON)
    configuration: Mapped[dict] = mapped_column(JSON)
    content: Mapped[dict] = mapped_column(JSON)
    content_hash: Mapped[str]
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime)


class ExportRow(Base):
    __tablename__ = "exports"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    presentation_id: Mapped[str] = mapped_column(ForeignKey("presentations.id"))
    format: Mapped[str]
    # Historical export metadata. Portable file exports leave this empty.
    target: Mapped[str | None]
    output_path: Mapped[str]
    file_hash: Mapped[str]
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)


class ImportRow(Base):
    __tablename__ = "imports"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    song_id: Mapped[str] = mapped_column(ForeignKey("songs.id"))
    revision_id: Mapped[str] = mapped_column(ForeignKey("song_revisions.id"))
    source: Mapped[str]
    duplicate: Mapped[bool]
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)


class SourceRow(Base):
    __tablename__ = "source_blobs"
    hash: Mapped[str] = mapped_column(String, primary_key=True)
    filename: Mapped[str]
    data: Mapped[bytes] = mapped_column(LargeBinary)
