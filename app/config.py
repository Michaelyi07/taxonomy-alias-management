# -*- coding: utf-8 -*-
"""config.py — 配置只从环境变量读取（统一技术约定）。"""
from __future__ import annotations

import os


def database_url() -> str:
    url = os.environ.get("DATABASE_URL", "")
    if not url:
        raise RuntimeError("ABORT: DATABASE_URL not set (fail closed)")
    return url
