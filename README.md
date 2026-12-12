# Taxonomy Aliases — 同义词与别名管理（会员空间平台 · 字典与标签中心）

仓库：<https://github.com/Michaelyi07/taxonomy-alias-management>（本 README 所在仓库；
平台交付方式条款允许「代码：GitHub 仓库或 PR 链接」，本单为自包含独立仓库交付）。

实现别名管理：`PUT /api/taxonomy/tags/{id}/aliases` 覆盖式更新别名列表 +
`normalize(dict, text)` 归一函数。自包含模块（依赖：无，可先 mock），
测试在真实 PostgreSQL 16 上实跑通过（8/8）。

## 技术栈（统一技术约定）

Python 3.11+（实跑 3.13.14）/ FastAPI / SQLAlchemy 2 / Alembic / PostgreSQL 16。
业务表含 id(UUID)、org_id、site_id、created_at、created_by、updated_at、deleted_at
（软删除）。配置只从环境变量读取（DATABASE_URL）。零第三方数据依赖（约定：不得引入
向境外发送数据的第三方 SDK）。

## 运行与测试方法

```bash
pip install -r requirements.txt

# 1) 环境变量（指向真实 PostgreSQL 16）
export DATABASE_URL="postgresql+psycopg://<user>:<pass>@<host>:5433/<db>"
export TEST_DATABASE_URL="postgresql+psycopg://tax_test:tax_test@127.0.0.1:5433/tax_test"

# 2) 建表（二选一，均可）
python -m alembic upgrade head                 # 迁移（ Alembic 正道）
python -c "from app.db import get_engine; from app.models import Base; Base.metadata.create_all(get_engine())"

# 3) 测试（真实 PostgreSQL 16 实跑为准；PG 不可达时自动回退本地 SQLite 离线模式）
python -m pytest tests/ -v

# 4) 本地起服务
uvicorn app.main:app --port 8000
```

## 接口

- `PUT /api/taxonomy/tags/{tag_id}/aliases`  body `{"aliases": [...]}`
  - 覆盖式更新：旧别名行软删除、新别名行插入；成功 200 返回新列表
  - 保存失败统一 422（订单口径）：别名 >20 字、数量 >15、提交列表内部重复、
    **与其他标签的名称或别名重复**（同一字典内）
  - 标签不存在 404
- `GET /api/taxonomy/normalize?dict_id=...&text=...`（归一查询，供搜索与 AI 抽取
  管线调用；404 = 无匹配）
- `normalize(db, dict_id, text)`（`app/service.py`，会话显式形态）与
  **`normalize_by_dict_ref(dict, text)`**（订单字面签名独立入口：`dict` 可为字典 id
  或字典对象，内部自管会话，AI 抽取管线可直接
  `from app.service import normalize_by_dict_ref as normalize` 后调用）：
  去首尾空白后与字典内标签名称或别名做大小写不敏感的精确匹配，
  命中返回 `{"id","name","dictionary_id","matched_by"}`，未命中返回 None（空）。
  匹配口径说明：订单函数契约为「返回匹配到的标准标签或空」（单词级确定性映射），
  未含模糊/子串匹配要求；搜索侧的同义词扩展由搜索管线基于别名表实现。

## 逐字口径说明

- 「同一字典内别名不能**与其他标签**的名称或别名重复」：按字面实现——与本标签自身
  名称相同不判冲突（订单未禁止；如需收紧请客户在验收时提出）。
- 大小写不敏感匹配仅用于归一宽容度（拉丁字符）；中文按精确匹配。

## 对接点（依赖其他工单的接口：无）

- 字典/标签 CRUD 由后续工单提供时，本模块的 `taxonomy_dictionaries` / `taxonomy_tags`
  表即为共享底座；标签不存在时本接口 404，调用方先建标签再设别名。
- AI 抽取管线调用 `normalize`（或 GET /api/taxonomy/normalize）把抽取词归一到标准标签。

## 测试结果（真实命令与原始输出，环境见验证记录）

```
$ python -m pytest tests/ -v
test_ac1_alias_conflicting_with_other_tag_name_fails PASSED      (AC1)
test_ac1b_alias_conflicting_with_other_tag_alias_fails PASSED    (AC1 扩展)
test_ac2_normalize_maps_alias_to_standard_tag PASSED             (AC2)
test_ac3_more_than_15_aliases_returns_422 PASSED                 (AC3)
test_alias_over_20_chars_returns_422 PASSED                      (范围句)
test_put_is_cover_style PASSED                                   (覆盖式语义)
test_duplicate_within_submission_returns_422 PASSED
test_put_unknown_tag_returns_404 PASSED
============================== 8 passed ==============================
```

数据库：PostgreSQL 16.9（真实运行，`SHOW data_directory` = 本机测试集群）；
迁移验证：`alembic upgrade head` 在独立空库上建出 taxonomy_dictionaries /
taxonomy_tags / taxonomy_tag_aliases 三表。
