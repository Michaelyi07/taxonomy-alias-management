# -*- coding: utf-8 -*-
"""models.py — 字典与标签中心·标签/别名模型（业务表约定全字段）。

约定：id(UUID)、org_id、site_id、created_at、created_by、updated_at、deleted_at
（软删除）；本单表：
  taxonomy_dictionaries  字典
  taxonomy_tags          标签（同一字典内 name 唯一，软删除行不占用唯一性）
  taxonomy_tag_aliases   别名（同一字典内 alias 唯一，软删除行不占用唯一性；
                          覆盖式更新 = 旧别名行软删除 + 新别名行插入）
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

import sqlalchemy as sa
from sqlalchemy import DateTime, ForeignKey, Index, String, Uuid, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

sa_text = sa.text


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class OrgMixin:
    org_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False, index=True)
    site_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False, index=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)


class SoftDeleteMixin:
    deleted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True, index=True)


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(),
        onupdate=utcnow)


class TaxonomyDictionary(Base, OrgMixin, TimestampMixin, SoftDeleteMixin):
    __tablename__ = "taxonomy_dictionaries"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid, primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(100), nullable=False)


class TaxonomyTag(Base, OrgMixin, TimestampMixin, SoftDeleteMixin):
    __tablename__ = "taxonomy_tags"
    __table_args__ = (
        # 同一字典内未删除标签名唯一（数据库级约束，别名查重的基准之一）
        Index("uq_taxonomy_tags_dict_name", "dictionary_id", "name", unique=True,
              postgresql_where=sa_text("deleted_at IS NULL"),
              sqlite_where=sa_text("deleted_at IS NULL")),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid, primary_key=True, default=uuid.uuid4)
    dictionary_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("taxonomy_dictionaries.id"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)

    aliases: Mapped[list["TaxonomyTagAlias"]] = relationship(
        back_populates="tag", lazy="selectin")


class TaxonomyTagAlias(Base, OrgMixin, TimestampMixin, SoftDeleteMixin):
    __tablename__ = "taxonomy_tag_aliases"
    __table_args__ = (
        # 同一字典内未删除别名唯一（数据库级约束，防并发重复）
        Index("uq_taxonomy_tag_aliases_dict_alias", "dictionary_id", "alias", unique=True,
              postgresql_where=sa_text("deleted_at IS NULL"),
              sqlite_where=sa_text("deleted_at IS NULL")),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid, primary_key=True, default=uuid.uuid4)
    tag_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("taxonomy_tags.id"), nullable=False, index=True)
    dictionary_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("taxonomy_dictionaries.id"), nullable=False, index=True)
    alias: Mapped[str] = mapped_column(String(20), nullable=False)

    tag: Mapped[TaxonomyTag] = relationship(back_populates="aliases")
