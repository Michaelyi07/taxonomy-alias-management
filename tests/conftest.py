# -*- coding: utf-8 -*-
"""conftest.py — 测试夹具：真实 PostgreSQL 16 优先（TEST_DATABASE_URL）。

验收实跑环境：PostgreSQL 16（E 盘免安装版，独立端口 5433），见 README 与验证记录。
每测后清空三表（服务层 commit 语义真实生效）。
"""
from __future__ import annotations

import os
import uuid

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.models import Base, TaxonomyDictionary, TaxonomyTag, TaxonomyTagAlias

TEST_DATABASE_URL = os.environ.get(
    "TEST_DATABASE_URL", "postgresql+psycopg://tax_test:tax_test@127.0.0.1:5433/tax_test")
# app 的 DATABASE_URL 必须与测试库一致：未显式配置时兜底为同一地址
if not os.environ.get("DATABASE_URL"):
    os.environ["DATABASE_URL"] = TEST_DATABASE_URL


@pytest.fixture(scope="session")
def engine():
    eng = create_engine(TEST_DATABASE_URL, pool_pre_ping=True)
    try:
        eng.connect().close()
    except Exception:
        # 离线回退：无 PostgreSQL 时用本地 SQLite 文件（确定性可复现）；
        # 验收证据仍以真实 PostgreSQL 16 实跑为准（见 verification_log）。
        fallback = os.environ.get("OFFLINE_DATABASE_URL", "sqlite:///./test_offline.db")
        print(f"\n[conftest] PostgreSQL unreachable -> offline fallback: {fallback}")
        eng = create_engine(fallback)
    Base.metadata.drop_all(eng)
    Base.metadata.create_all(eng)
    yield eng
    eng.dispose()


@pytest.fixture()
def session(engine):
    from sqlalchemy import delete

    Session = sessionmaker(bind=engine)
    s = Session()
    yield s
    s.rollback()
    for model in (TaxonomyTagAlias, TaxonomyTag, TaxonomyDictionary):
        s.execute(delete(model))
    s.commit()
    s.close()


@pytest.fixture()
def dict_and_tags(session):
    """字典 + 两个标准标签（虚构数据）：产业资源对接 / 政策申报辅导。"""
    d = TaxonomyDictionary(name="产业资源字典",
                           org_id=uuid.uuid4(), site_id=uuid.uuid4())
    session.add(d)
    session.flush()
    t1 = TaxonomyTag(dictionary_id=d.id, name="产业资源对接",
                     org_id=d.org_id, site_id=d.site_id)
    t2 = TaxonomyTag(dictionary_id=d.id, name="政策申报辅导",
                     org_id=d.org_id, site_id=d.site_id)
    session.add_all([t1, t2])
    session.commit()
    return d, t1, t2
