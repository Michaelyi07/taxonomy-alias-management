# -*- coding: utf-8 -*-
"""db.py — SQLAlchemy 2 引擎与会话（同步，惰性初始化）。

约定：配置与密钥只从环境变量读取；业务库为 PostgreSQL 16（本仓库测试亦在真实
PostgreSQL 16 上实跑，见 README）。惰性创建使测试可在运行时注入 DATABASE_URL。
"""
from __future__ import annotations

from collections.abc import Iterator

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from .config import database_url

_engine = None
_SessionLocal = None


def get_engine():
    global _engine, _SessionLocal
    if _engine is None:
        _engine = create_engine(database_url(), pool_pre_ping=True)
        _SessionLocal = sessionmaker(bind=_engine, autoflush=False, expire_on_commit=False)
    return _engine


def reset_engine() -> None:
    """测试/部署配置变更后重建引擎（生产进程内无需调用）。"""
    global _engine, _SessionLocal
    _engine = None
    _SessionLocal = None


def get_session() -> Iterator[Session]:
    get_engine()
    session = _SessionLocal()
    try:
        yield session
    finally:
        session.close()
