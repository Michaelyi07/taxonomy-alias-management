# Verification Log — 同义词与别名管理（验证记录）

> 环境（python -m pip show 实测，与实跑解释器一致）：Windows 10 (19045) /
> Python 3.13.14 / FastAPI 0.165.2 / SQLAlchemy 2.0.44 / Alembic 1.20.1 /
> psycopg 3.3.9 / pytest 9.2.0
> 数据库：PostgreSQL 16.9（真实运行；本机测试集群，`SHOW data_directory` 见下，
> 独立端口 5433；未触碰任何其他系统的数据库实例）。

## 1. 数据库版本实证

```
$ psql -h 127.0.0.1 -p 5433 -U postgres -d postgres -c "select version()"
 PostgreSQL 16.9, compiled by Visual C++ build 1943, 64-bit
$ psql ... -t -c "show data_directory"
 D:/tmp/pg16/data
```

## 2. 测试（AC1/AC2/AC3 + 边界；真实命令，原始输出见 evidence/pytest_output.txt，
##    本机解释器路径已以 <python-env> 占位符脱敏，其余未改动）

```
$ TEST_DATABASE_URL=postgresql+psycopg://tax_test:tax_test@127.0.0.1:5433/tax_test \
  python -m pytest tests/ -v
test_ac1_alias_conflicting_with_other_tag_name_fails PASSED      ← AC1
test_ac1b_alias_conflicting_with_other_tag_alias_fails PASSED    ← AC1 扩展
test_ac2_normalize_maps_alias_to_standard_tag PASSED             ← AC2
test_ac3_more_than_15_aliases_returns_422 PASSED                 ← AC3
test_alias_over_20_chars_returns_422 PASSED                      ← 范围句(≤20字)
test_put_is_cover_style PASSED                                   ← 覆盖式语义
test_duplicate_within_submission_returns_422 PASSED
test_put_unknown_tag_returns_404 PASSED
======================== 8 passed, 1 warning in 4.49s =========================
```

## 3. Alembic 迁移实跑（独立空库 tax_test_mig）

```
$ DATABASE_URL=...tax_test_mig python -m alembic upgrade head
INFO  [alembic.runtime.migration] Running upgrade  -> 0001_taxonomy
$ psql ... -d tax_test_mig -c "\dt"
 public | alembic_version | table
 public | taxonomy_dictionaries | table
 public | taxonomy_tag_aliases  | table
 public | taxonomy_tags         | table
```

## 4. 逐字核对（订单范围句逐项）

- 「PUT /api/taxonomy/tags/{id}/aliases 覆盖式更新」→ app/main.py put_aliases +
  app/service.py replace_aliases（旧别名软删除+新插入），test_put_is_cover_style 实证；
- 「每个别名不超过 20 字，最多 15 个」→ validate_aliases（MAX_ALIAS_LEN=20 /
  MAX_ALIASES=15），21 字与 16 个用例均 422（恰 20 字 200）；
- 「同一字典内别名不能与其他标签的名称或别名重复」→ validate_no_cross_tag_conflict
  （范围=同字典、排除本标签自身——订单逐字「与其他标签」；README 注明口径）；
- 「normalize(dict, text) 返回匹配到的标准标签或空」→ app/service.py normalize，
  AC2 测试覆盖别名/名称/未命中/大小写不敏感。
