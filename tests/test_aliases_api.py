# -*- coding: utf-8 -*-
"""test_aliases_api.py — 订单三条验收标准的真实测试（真实 PostgreSQL 16 上运行）。

AC1 别名与其他标签名称重复时保存失败
AC2 normalize 能把别名映射到标准标签
AC3 别名数量超过 15 个时返回 422
另附：20 字上限、覆盖式语义、提交列表内部重复、404、归一未命中返回空。
"""
from __future__ import annotations

import os
import uuid

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.service import normalize


@pytest.fixture()
def client(session, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", os.environ["DATABASE_URL"])
    from app import db as app_db
    app_db.reset_engine()
    with TestClient(app) as c:
        yield c
    app_db.reset_engine()


def test_ac1_alias_conflicting_with_other_tag_name_fails(client, dict_and_tags):
    """AC1：别名与其他标签名称重复时保存失败（422）。"""
    _, t1, t2 = dict_and_tags
    r = client.put(f"/api/taxonomy/tags/{t1.id}/aliases",
                   json={"aliases": ["对接资源", "政策申报辅导"]})  # 后者 = t2 名称
    assert r.status_code == 422, r.text
    assert "重复" in r.json()["detail"]


def test_ac1b_alias_conflicting_with_other_tag_alias_fails(client, dict_and_tags):
    """AC1 扩展：与其他标签的别名重复同样失败。"""
    _, t1, t2 = dict_and_tags
    r = client.put(f"/api/taxonomy/tags/{t2.id}/aliases", json={"aliases": ["申报助手"]})
    assert r.status_code == 200, r.text
    r = client.put(f"/api/taxonomy/tags/{t1.id}/aliases", json={"aliases": ["申报助手"]})
    assert r.status_code == 422, r.text


def test_ac2_normalize_maps_alias_to_standard_tag(client, dict_and_tags, session):
    """AC2：normalize 把别名映射到标准标签；未命中返回空。"""
    d, t1, _ = dict_and_tags
    r = client.put(f"/api/taxonomy/tags/{t1.id}/aliases",
                   json={"aliases": ["产业对接", "资源直连"]})
    assert r.status_code == 200, r.text
    # 函数本体（订单签名 normalize(dict, text)）
    hit = normalize(session, d.id, "产业对接")
    assert hit is not None
    assert hit["id"] == str(t1.id)
    assert hit["name"] == "产业资源对接"
    assert hit["matched_by"] == "alias"
    # 名称也归一到标准标签
    hit = normalize(session, d.id, "产业资源对接")
    assert hit is not None and hit["matched_by"] == "name"
    # 未命中返回空
    assert normalize(session, d.id, "完全不相关的词") is None
    # 大小写不敏感（拉丁别名）
    r = client.put(f"/api/taxonomy/tags/{t1.id}/aliases",
                   json={"aliases": ["Gold Partner", "资源直连"]})
    assert r.status_code == 200, r.text
    assert normalize(session, d.id, "  gold partner  ")["id"] == str(t1.id)


def test_ac3_more_than_15_aliases_returns_422(client, dict_and_tags):
    """AC3：别名数量超过 15 个时返回 422。"""
    _, t1, _ = dict_and_tags
    r = client.put(f"/api/taxonomy/tags/{t1.id}/aliases",
                   json={"aliases": [f"别名{i:02d}" for i in range(16)]})
    assert r.status_code == 422, r.text


def test_alias_over_20_chars_returns_422(client, dict_and_tags):
    """范围句：每个别名不超过 20 字（21 字 → 422）。"""
    _, t1, _ = dict_and_tags
    r = client.put(f"/api/taxonomy/tags/{t1.id}/aliases",
                   json={"aliases": ["字" * 21]})
    assert r.status_code == 422, r.text
    # 恰好 20 字合法
    r = client.put(f"/api/taxonomy/tags/{t1.id}/aliases",
                   json={"aliases": ["字" * 20]})
    assert r.status_code == 200, r.text


def test_put_is_cover_style(client, dict_and_tags, session):
    """覆盖式更新：旧别名被替换，normalize 对旧别名返回空。"""
    d, t1, _ = dict_and_tags
    r = client.put(f"/api/taxonomy/tags/{t1.id}/aliases",
                   json={"aliases": ["旧别名一", "旧别名二"]})
    assert r.status_code == 200
    r = client.put(f"/api/taxonomy/tags/{t1.id}/aliases",
                   json={"aliases": ["新别名"]})
    assert r.status_code == 200
    assert r.json()["aliases"] == ["新别名"]
    assert normalize(session, d.id, "旧别名一") is None
    assert normalize(session, d.id, "新别名") is not None


def test_duplicate_within_submission_returns_422(client, dict_and_tags):
    _, t1, _ = dict_and_tags
    r = client.put(f"/api/taxonomy/tags/{t1.id}/aliases",
                   json={"aliases": ["重复别名", "重复别名"]})
    assert r.status_code == 422, r.text


def test_put_unknown_tag_returns_404(client):
    r = client.put(f"/api/taxonomy/tags/{uuid.uuid4()}/aliases",
                   json={"aliases": ["任意"]})
    assert r.status_code == 404, r.text


def test_literal_signature_normalize_dict_text(dict_and_tags, session):
    """订单字面签名 normalize(dict, text)：dict 为字典 id 或字典对象均可。"""
    from app.service import normalize_by_dict_ref as normalize
    d, t1, _ = dict_and_tags
    session.execute(__import__("app.models", fromlist=["TaxonomyTagAlias"]).TaxonomyTagAlias.__table__.insert().values(
        tag_id=t1.id, dictionary_id=d.id, alias="产业对接",
        org_id=t1.org_id, site_id=t1.site_id))
    session.commit()
    hit = normalize(d.id, "产业对接")           # dict = 字典 id
    assert hit is not None and hit["id"] == str(t1.id)
    hit = normalize(d, "产业对接")              # dict = 字典对象
    assert hit is not None and hit["name"] == "产业资源对接"
    assert normalize(d.id, "不存在词") is None
