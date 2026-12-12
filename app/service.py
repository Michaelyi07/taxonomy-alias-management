# -*- coding: utf-8 -*-
"""service.py — 别名校验与覆盖式更新 + normalize 归一函数（本单核心）。

订单逐字口径：
  - PUT /api/taxonomy/tags/{id}/aliases 覆盖式更新别名列表；
  - 每个别名不超过 20 字，最多 15 个；
  - 同一字典内别名不能与其他标签的名称或别名重复（「其他标签」不含本标签自身）；
  - normalize(dict, text) 返回匹配到的标准标签或空。
"""
from __future__ import annotations

import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .models import TaxonomyTag, TaxonomyTagAlias, utcnow

MAX_ALIAS_LEN = 20
MAX_ALIASES = 15


class AliasValidationError(ValueError):
    """校验失败（映射为 HTTP 422）。"""


def _clean(aliases: list[str]) -> list[str]:
    """逐项去首尾空白；空项视为校验失败。返回清洗后的列表。"""
    cleaned = [a.strip() for a in aliases]
    if any(a == "" for a in cleaned):
        raise AliasValidationError("别名不能为空字符串")
    return cleaned


def validate_aliases(aliases: list[str]) -> list[str]:
    """订单校验：≤15 个、每个 ≤20 字、提交列表内部无重复。失败抛 AliasValidationError。"""
    cleaned = _clean(aliases)
    if len(cleaned) > MAX_ALIASES:
        raise AliasValidationError(f"别名数量超过 {MAX_ALIASES} 个上限")
    for a in cleaned:
        if len(a) > MAX_ALIAS_LEN:
            raise AliasValidationError(f"别名超过 {MAX_ALIAS_LEN} 字上限: {a[:30]}")
    if len(set(cleaned)) != len(cleaned):
        raise AliasValidationError("提交的别名列表内部存在重复")
    return cleaned


def validate_no_cross_tag_conflict(
    db: Session, dictionary_id: uuid.UUID, tag_id: uuid.UUID, aliases: list[str]
) -> None:
    """同一字典内：别名不得与其他标签的名称或其他标签的别名重复（本标签自身除外）。"""
    lowered = {a.lower() for a in aliases}
    # 其他标签的名称
    names = db.scalars(
        select(TaxonomyTag.name).where(
            TaxonomyTag.dictionary_id == dictionary_id,
            TaxonomyTag.id != tag_id,
            TaxonomyTag.deleted_at.is_(None),
        )
    ).all()
    hit = next((n for n in names if n.lower() in lowered), None)
    if hit is not None:
        raise AliasValidationError(f"别名与其他标签的名称重复: {hit}")
    # 其他标签的别名
    alias_rows = db.scalars(
        select(TaxonomyTagAlias.alias).where(
            TaxonomyTagAlias.dictionary_id == dictionary_id,
            TaxonomyTagAlias.tag_id != tag_id,
            TaxonomyTagAlias.deleted_at.is_(None),
        )
    ).all()
    hit = next((a for a in alias_rows if a.lower() in lowered), None)
    if hit is not None:
        raise AliasValidationError(f"别名与其他标签的别名重复: {hit}")


def replace_aliases(
    db: Session, tag: TaxonomyTag, aliases: list[str]
) -> list[str]:
    """覆盖式更新：旧别名行软删除，新别名行插入；返回新别名列表。"""
    cleaned = validate_aliases(aliases)
    validate_no_cross_tag_conflict(db, tag.dictionary_id, tag.id, cleaned)
    now = utcnow()
    for row in db.scalars(
        select(TaxonomyTagAlias).where(
            TaxonomyTagAlias.tag_id == tag.id,
            TaxonomyTagAlias.deleted_at.is_(None),
        )
    ):
        row.deleted_at = now
    for a in cleaned:
        db.add(TaxonomyTagAlias(
            tag_id=tag.id, dictionary_id=tag.dictionary_id, alias=a,
            org_id=tag.org_id, site_id=tag.site_id, created_by=tag.created_by))
    db.commit()
    return cleaned


def normalize(
    db: Session, dict_id: uuid.UUID, text: str
) -> dict | None:
    """normalize(dict, text)：把抽取到的词按别名映射到标准标签。

    匹配规则：去除首尾空白后，与字典内标签名称或别名做大小写不敏感的精确匹配；
    命中返回 {"id", "name", "dictionary_id", "matched_by"}；未命中返回 None（空）。
    """
    q = text.strip()
    if not q:
        return None
    key = q.casefold()
    # 名称命中（标准标签）
    tag = db.scalars(
        select(TaxonomyTag).where(
            TaxonomyTag.dictionary_id == dict_id,
            TaxonomyTag.deleted_at.is_(None),
            func.lower(TaxonomyTag.name) == key,
        )
    ).first()
    if tag is not None:
        return {"id": str(tag.id), "name": tag.name,
                "dictionary_id": str(tag.dictionary_id), "matched_by": "name"}
    # 别名命中（未软删除行）
    alias_row = db.scalars(
        select(TaxonomyTagAlias).where(
            TaxonomyTagAlias.dictionary_id == dict_id,
            TaxonomyTagAlias.deleted_at.is_(None),
            func.lower(TaxonomyTagAlias.alias) == key,
        )
    ).first()
    if alias_row is not None:
        tag = db.scalars(
            select(TaxonomyTag).where(
                TaxonomyTag.id == alias_row.tag_id,
                TaxonomyTag.deleted_at.is_(None),
            )
        ).first()
        if tag is not None:
            return {"id": str(tag.id), "name": tag.name,
                    "dictionary_id": str(tag.dictionary_id), "matched_by": "alias"}
    return None


def normalize_by_dict_ref(dict_ref, text: str) -> dict | None:
    """订单字面签名 normalize(dict, text) 的独立入口。

    dict_ref 可以是字典 id（UUID/str）或带 .id 的字典对象；内部自管会话
    （DATABASE_URL 环境变量，惰性引擎），便于 AI 抽取管线直接调用：
        from app.service import normalize_by_dict_ref as normalize
        normalize(dict_id_or_obj, extracted_word)
    命中返回标准标签 dict，未命中返回 None（空）。
    """
    from . import db as _db  # 惰性引擎会话

    dict_id = dict_ref.id if hasattr(dict_ref, "id") else dict_ref
    _db.get_engine()
    session = _db._SessionLocal()
    try:
        return normalize(session, dict_id, text)
    finally:
        session.close()
