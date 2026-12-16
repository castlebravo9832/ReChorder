import re
import unicodedata
from uuid import UUID, uuid4

from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session, sessionmaker

from rechorder.core.models import Presentation, Song, digest
from rechorder.storage.models import (
    ImportRow,
    PresentationRow,
    RevisionRow,
    SongRow,
    SourceRow,
    now,
)


class ConflictError(ValueError):
    pass


def normalized(value: str) -> str:
    return re.sub(r"[^\w]+", " ", unicodedata.normalize("NFKC", value).casefold()).strip()


class Repository:
    def __init__(self, sessions: sessionmaker[Session]):
        self.sessions = sessions

    def latest_songs(self) -> list[Song]:
        latest = (
            select(RevisionRow.song_id, func.max(RevisionRow.number).label("number"))
            .group_by(RevisionRow.song_id)
            .subquery()
        )
        with self.sessions() as session:
            return [
                Song.model_validate(row.content)
                for row in session.scalars(
                    select(RevisionRow).join(
                        latest,
                        and_(
                            RevisionRow.song_id == latest.c.song_id,
                            RevisionRow.number == latest.c.number,
                        ),
                    )
                )
            ]

    def get_song(self, song_id: str, revision_id: str | None = None) -> Song:
        with self.sessions() as session:
            query = select(RevisionRow).where(RevisionRow.song_id == song_id)
            if revision_id:
                query = query.where(RevisionRow.id == revision_id)
            row = session.scalars(query.order_by(RevisionRow.number.desc())).first()
            if row is None:
                raise LookupError("Song or revision not found")
            return Song.model_validate(row.content)

    def list_songs(self, search: str = "") -> list[dict]:
        with self.sessions() as session:
            query = select(SongRow).order_by(SongRow.updated_at.desc())
            if search:
                query = query.where(
                    or_(
                        SongRow.normalized_title.contains(normalized(search)),
                        SongRow.ccli_number.contains(search),
                    )
                )
            return [
                {
                    "id": s.id,
                    "title": s.title,
                    "ccli_number": s.ccli_number,
                    "updated_at": s.updated_at.isoformat(),
                    **s.metadata_json,
                }
                for s in session.scalars(query)
            ]

    def revisions(self, song_id: str) -> list[dict]:
        with self.sessions() as session:
            return [
                {
                    "id": r.id,
                    "number": r.number,
                    "content_hash": r.content_hash,
                    "created_at": r.created_at.isoformat(),
                }
                for r in session.scalars(
                    select(RevisionRow)
                    .where(RevisionRow.song_id == song_id)
                    .order_by(RevisionRow.number.desc())
                )
            ]

    def save_song(
        self,
        incoming: Song,
        *,
        expected_revision: str | None = None,
        source: str | None = None,
        upload: SourceRow | None = None,
    ) -> tuple[Song, bool]:
        song = incoming.model_copy(deep=True)
        content_hash = digest(song.canonical_content())
        with self.sessions.begin() as session:
            row = session.get(SongRow, str(song.id))
            if expected_revision and row is None:
                raise LookupError("Song not found")
            if row is None and song.ccli_number:
                row = session.scalar(select(SongRow).where(SongRow.ccli_number == song.ccli_number))
            if row is None:
                # Exact canonical content is stronger evidence than a filename.
                same = session.scalar(
                    select(RevisionRow).where(RevisionRow.content_hash == content_hash)
                )
                if same:
                    row = session.get(SongRow, same.song_id)
            if row is None:
                candidates = session.scalars(
                    select(SongRow).where(SongRow.normalized_title == normalized(song.title))
                )
                authors = sorted(normalized(a) for a in song.authors)
                row = next(
                    (
                        r
                        for r in candidates
                        if sorted(normalized(a) for a in r.metadata_json.get("authors", []))
                        == authors
                        and (
                            not song.ccli_number
                            or not r.ccli_number
                            or r.ccli_number == song.ccli_number
                        )
                    ),
                    None,
                )
            latest = None
            if row:
                latest = session.scalars(
                    select(RevisionRow)
                    .where(RevisionRow.song_id == row.id)
                    .order_by(RevisionRow.number.desc())
                ).first()
            if expected_revision and latest and latest.id != expected_revision:
                raise ConflictError("This song has changed. Reopen it before saving your edits")
            if latest and latest.content_hash == content_hash:
                saved = Song.model_validate(latest.content)
                if source is not None:
                    session.add(
                        ImportRow(
                            id=str(uuid4()),
                            song_id=str(saved.id),
                            revision_id=str(saved.revision_id),
                            source=source,
                            duplicate=True,
                        )
                    )
                return saved, True
            if latest and row and source is not None and expected_revision is None:
                # Matching identity with changed lyrics requires deliberate editor review.
                raise ConflictError(
                    f"A matching song already exists ({row.id}). Open it and save reviewed changes as a new revision"
                )
            if row is None:
                row = SongRow(
                    id=str(song.id),
                    title=song.title,
                    normalized_title=normalized(song.title),
                    ccli_number=song.ccli_number,
                    metadata_json={},
                )
                session.add(row)
                session.flush()
            if source is not None and song.source_blob_hash:
                if session.get(SourceRow, song.source_blob_hash) is None:
                    if upload is None or upload.hash != song.source_blob_hash:
                        raise ValueError("Original upload not found. Preview the file again")
                    session.add(upload)
            song.id = UUID(row.id)
            song.revision_id = uuid4()
            song.revision_number = latest.number + 1 if latest else 1
            song.content_hash = content_hash
            # Revalidate string UUIDs coming from the persistence model.
            song = Song.model_validate(song.model_dump())
            row.title = song.title
            row.normalized_title = normalized(song.title)
            row.ccli_number = song.ccli_number
            row.metadata_json = {"authors": song.authors, "revision_number": song.revision_number}
            row.updated_at = now()
            session.add(
                RevisionRow(
                    id=str(song.revision_id),
                    song_id=str(song.id),
                    number=song.revision_number,
                    content=song.model_dump(mode="json"),
                    content_hash=content_hash,
                    source_provenance=[p.model_dump() for p in song.provenance],
                )
            )
            session.flush()
            if source is not None:
                session.add(
                    ImportRow(
                        id=str(uuid4()),
                        song_id=str(song.id),
                        revision_id=str(song.revision_id),
                        source=source,
                        duplicate=False,
                    )
                )
            return song, False

    def save_presentation(self, presentation: Presentation) -> Presentation:
        with self.sessions.begin() as session:
            session.add(
                PresentationRow(
                    id=str(presentation.id),
                    revision_id=str(presentation.revision_id),
                    arrangement=presentation.arrangement,
                    configuration=presentation.config.model_dump(mode="json"),
                    content=presentation.model_dump(mode="json"),
                    content_hash=presentation.content_hash,
                )
            )
        return presentation

    def presentation(self, presentation_id: str) -> Presentation:
        with self.sessions() as session:
            row = session.get(PresentationRow, presentation_id)
            if row is None or row.deleted_at is not None:
                raise LookupError("Presentation not found")
            return Presentation.model_validate(row.content)

    def presentations(self, song_id: str) -> list[dict]:
        with self.sessions() as session:
            rows = session.scalars(
                select(PresentationRow)
                .join(RevisionRow, RevisionRow.id == PresentationRow.revision_id)
                .where(RevisionRow.song_id == song_id, PresentationRow.deleted_at.is_(None))
                .order_by(PresentationRow.created_at.desc())
            )
            return [
                {
                    "id": r.id,
                    "title": r.content["title"],
                    "slides": len(r.content["slides"]),
                    "revision_id": r.revision_id,
                    "created_at": r.created_at.isoformat(),
                }
                for r in rows
            ]

    def delete_presentation(self, presentation_id: str) -> None:
        with self.sessions.begin() as session:
            row = session.get(PresentationRow, presentation_id)
            if row is None:
                raise LookupError("Arrangement not found")
            if row.deleted_at is None:
                row.deleted_at = now()
