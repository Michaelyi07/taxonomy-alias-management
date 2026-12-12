# -*- coding: utf-8 -*-
"""首个迁移：字典/标签/别名三表（业务表约定全字段 + 软删除）。

Revision ID: 0001_taxonomy
Revises:
Create Date: 2026-12-12
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0001_taxonomy"
down_revision = None
branch_labels = None
depends_on = None


def _base_columns() -> list[sa.Column]:
    return [
        sa.Column("org_id", sa.Uuid(), nullable=False, index=False),
        sa.Column("site_id", sa.Uuid(), nullable=False, index=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.func.now()),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
    ]


def upgrade() -> None:
    op.create_table(
        "taxonomy_dictionaries",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("name", sa.String(100), nullable=False),
        *_base_columns(),
    )
    op.create_table(
        "taxonomy_tags",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("dictionary_id", sa.Uuid(),
                  sa.ForeignKey("taxonomy_dictionaries.id"), nullable=False),
        sa.Column("name", sa.String(100), nullable=False),
        *_base_columns(),
    )
    op.create_index("ix_taxonomy_tags_dictionary_id", "taxonomy_tags", ["dictionary_id"])
    op.create_index("uq_taxonomy_tags_dict_name", "taxonomy_tags",
                    ["dictionary_id", "name"], unique=True,
                    postgresql_where=sa.text("deleted_at IS NULL"))
    op.create_table(
        "taxonomy_tag_aliases",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("tag_id", sa.Uuid(),
                  sa.ForeignKey("taxonomy_tags.id"), nullable=False),
        sa.Column("dictionary_id", sa.Uuid(),
                  sa.ForeignKey("taxonomy_dictionaries.id"), nullable=False),
        sa.Column("alias", sa.String(20), nullable=False),
        *_base_columns(),
    )
    op.create_index("ix_taxonomy_tag_aliases_tag_id", "taxonomy_tag_aliases", ["tag_id"])
    op.create_index("ix_taxonomy_tag_aliases_dictionary_id", "taxonomy_tag_aliases",
                    ["dictionary_id"])
    op.create_index("uq_taxonomy_tag_aliases_dict_alias", "taxonomy_tag_aliases",
                    ["dictionary_id", "alias"], unique=True,
                    postgresql_where=sa.text("deleted_at IS NULL"))


def downgrade() -> None:
    op.drop_table("taxonomy_tag_aliases")
    op.drop_table("taxonomy_tags")
    op.drop_table("taxonomy_dictionaries")
