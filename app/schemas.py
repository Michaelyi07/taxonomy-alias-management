# -*- coding: utf-8 -*-
"""schemas.py — Pydantic 请求/响应模型（422 语义由显式校验抛出）。"""
from __future__ import annotations

from pydantic import BaseModel, Field


class AliasesPutRequest(BaseModel):
    aliases: list[str] = Field(..., description="覆盖式别名列表（≤15 个，每个 ≤20 字）")


class AliasesPutResponse(BaseModel):
    tag_id: str
    aliases: list[str]


class NormalizeResponse(BaseModel):
    id: str
    name: str
    dictionary_id: str
    matched_by: str
