"""Initial immutable-song and export-history schema.

Revision ID: 0001
"""

import sqlalchemy as sa
from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "songs",
        sa.Column("id", sa.String, primary_key=True),
        sa.Column("title", sa.String, nullable=False),
        sa.Column("normalized_title", sa.String, nullable=False, index=True),
        sa.Column("ccli_number", sa.String, unique=True),
        sa.Column("metadata_json", sa.JSON, nullable=False),
        sa.Column("created_at", sa.DateTime, nullable=False),
        sa.Column("updated_at", sa.DateTime, nullable=False),
    )
    op.create_table(
        "song_revisions",
        sa.Column("id", sa.String, primary_key=True),
        sa.Column("song_id", sa.String, sa.ForeignKey("songs.id"), nullable=False, index=True),
        sa.Column("number", sa.Integer, nullable=False),
        sa.Column("content", sa.JSON, nullable=False),
        sa.Column("content_hash", sa.String, nullable=False, index=True),
        sa.Column("source_provenance", sa.JSON, nullable=False),
        sa.Column("created_at", sa.DateTime, nullable=False),
        sa.UniqueConstraint("song_id", "number"),
    )
    op.create_table(
        "presentations",
        sa.Column("id", sa.String, primary_key=True),
        sa.Column("revision_id", sa.String, sa.ForeignKey("song_revisions.id"), nullable=False),
        sa.Column("arrangement", sa.JSON, nullable=False),
        sa.Column("configuration", sa.JSON, nullable=False),
        sa.Column("content", sa.JSON, nullable=False),
        sa.Column("content_hash", sa.String, nullable=False),
        sa.Column("created_at", sa.DateTime, nullable=False),
    )
    op.create_table(
        "exports",
        sa.Column("id", sa.String, primary_key=True),
        sa.Column("presentation_id", sa.String, sa.ForeignKey("presentations.id"), nullable=False),
        sa.Column("format", sa.String, nullable=False),
        sa.Column("target", sa.String, nullable=False),
        sa.Column("output_path", sa.String, nullable=False),
        sa.Column("file_hash", sa.String, nullable=False),
        sa.Column("created_at", sa.DateTime, nullable=False),
    )
    op.create_table(
        "imports",
        sa.Column("id", sa.String, primary_key=True),
        sa.Column("song_id", sa.String, sa.ForeignKey("songs.id"), nullable=False),
        sa.Column("revision_id", sa.String, sa.ForeignKey("song_revisions.id"), nullable=False),
        sa.Column("source", sa.String, nullable=False),
        sa.Column("duplicate", sa.Boolean, nullable=False),
        sa.Column("created_at", sa.DateTime, nullable=False),
    )
    op.create_table(
        "source_blobs",
        sa.Column("hash", sa.String, primary_key=True),
        sa.Column("filename", sa.String, nullable=False),
        sa.Column("data", sa.LargeBinary, nullable=False),
    )
    op.create_table(
        "external_links",
        sa.Column("id", sa.String, primary_key=True),
        sa.Column("presentation_id", sa.String, sa.ForeignKey("presentations.id"), nullable=False),
        sa.Column("instance", sa.String, nullable=False),
        sa.Column("external_id", sa.String, nullable=False),
        sa.Column("last_hash", sa.String),
        sa.Column("status", sa.String, nullable=False),
    )
    op.execute(
        "CREATE TRIGGER immutable_revision_update BEFORE UPDATE ON song_revisions BEGIN SELECT RAISE(ABORT, 'Song revisions are immutable'); END"
    )
    op.execute(
        "CREATE TRIGGER immutable_revision_delete BEFORE DELETE ON song_revisions BEGIN SELECT RAISE(ABORT, 'Song revisions are immutable'); END"
    )


def downgrade() -> None:
    for table in [
        "external_links",
        "source_blobs",
        "imports",
        "exports",
        "presentations",
        "song_revisions",
        "songs",
    ]:
        op.drop_table(table)
