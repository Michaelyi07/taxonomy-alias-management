# -*- coding: utf-8 -*-
"""main.py — FastAPI 应用：PUT /api/taxonomy/tags/{tag_id}/aliases + normalize 查询。

对接点说明（README 同步）：本单自包含，无外部工单依赖；标签/字典由调用方或
后续工单的 CRUD 提供，本单提供别名覆盖式更新与归一。
"""
from __future__ import annotations

import uuid

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.responses import JSONResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from .db import get_session
from .models import TaxonomyTag
from .schemas import AliasesPutRequest, AliasesPutResponse, NormalizeResponse
from .service import AliasValidationError, normalize, replace_aliases

app = FastAPI(title="taxonomy-aliases", version="1.0.0")


def _get_tag_or_404(db: Session, tag_id: uuid.UUID) -> TaxonomyTag:
    tag = db.scalars(
        select(TaxonomyTag).where(
            TaxonomyTag.id == tag_id, TaxonomyTag.deleted_at.is_(None))
    ).first()
    if tag is None:
        raise HTTPException(status_code=404, detail="tag not found")
    return tag


@app.put("/api/taxonomy/tags/{tag_id}/aliases", response_model=AliasesPutResponse)
def put_aliases(
    tag_id: uuid.UUID,
    body: AliasesPutRequest,
    db: Session = Depends(get_session),
) -> AliasesPutResponse:
    tag = _get_tag_or_404(db, tag_id)
    try:
        aliases = replace_aliases(db, tag, body.aliases)
    except AliasValidationError as e:
        # 订单口径：重复/超限均为保存失败，统一 422
        return JSONResponse(status_code=422, content={"detail": str(e)})
    return AliasesPutResponse(tag_id=str(tag.id), aliases=aliases)


@app.get("/api/taxonomy/normalize", response_model=NormalizeResponse)
def normalize_query(
    dict_id: uuid.UUID = Query(..., alias="dict_id"),
    text: str = Query(..., min_length=1),
    db: Session = Depends(get_session),
) -> NormalizeResponse:
    """归一查询（供搜索与 AI 抽取管线调用；函数本体在 app/service.normalize）。"""
    hit = normalize(db, dict_id, text)
    if hit is None:
        raise HTTPException(status_code=404, detail="no match")
    return NormalizeResponse(**hit)
